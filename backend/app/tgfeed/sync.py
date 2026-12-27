"""Synchronization of public channels through the tgfeed RSS sidecar.

This module deliberately does not import or touch the Telethon client. Public
channels (``channel.source == "web"``) are synced by fetching RSS from the
internal tgfeed service, storing posts/photos locally, and preserving the same
read/bookmark state semantics as the MTProto sync path.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.channel import Channel
from app.models.media import Media
from app.models.post import Post
from app.models.post_media import PostMedia
from app.models.reading_state import ReadingState
from app.models.sync_state import SynchronizationState
from app.services.channel_service import ChannelService
from app.tgfeed import client as tgfeed_client
from app.tgfeed import media_downloader
from app.tgfeed.parser import ParsedChannel, ParsedPost, ParsedVideo

logger = logging.getLogger("telegramfeed.tgfeed.sync")

WEB_SOURCE = "web"
MAX_WEB_CONCURRENCY = 3


@dataclass
class _WebMedia:
    kind: str  # "photo" or "video"
    url: str
    video: Optional[ParsedVideo] = None


async def fetch_channel_feed(username: str) -> ParsedChannel:
    """Indirection so tests can monkeypatch either this module or the client."""
    return await tgfeed_client.fetch_channel_feed(username)


async def download_web_photo(*args, **kwargs):
    """Indirection so tests can monkeypatch either this module or the downloader."""
    return await media_downloader.download_web_photo(*args, **kwargs)


async def download_web_video(*args, **kwargs):
    """Indirection so tests can monkeypatch either this module or the downloader."""
    return await media_downloader.download_web_video(*args, **kwargs)


class WebSyncService:
    """Sync public channels from tgfeed RSS into the database."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.channel_service = ChannelService(session)

    async def sync_channel(self, channel: Channel, limit: Optional[int] = None) -> dict:
        """Synchronize a single web channel. Returns the standard stats dict.

        ``limit`` is accepted for API parity with the MTProto sync service but is
        ignored: tgfeed exposes roughly the latest 20 posts and does not accept a
        history limit.
        """
        channel_id = channel.id
        min_id = channel.synced_message_id or 0
        fetched = 0
        inserted = 0
        updated = 0
        last_message_id = min_id

        username = channel.username
        if not username:
            error = "unresolved channel: missing username"
            logger.error("Channel not resolvable for web sync (channel_id=%s)", channel_id)
            await self.channel_service.set_sync_state(
                channel_id, last_sync_status="error", last_sync_error=error
            )
            return {
                "channel_id": channel_id,
                "fetched": 0,
                "inserted": 0,
                "updated": 0,
                "last_message_id": last_message_id,
                "status": "error",
            }

        try:
            parsed = await fetch_channel_feed(username)
        except Exception as exc:
            error = str(exc)[:2000] or exc.__class__.__name__
            logger.warning("Web sync fetch failed for channel %s: %s", channel_id, error)
            # No database writes have happened yet for this attempt, so do not
            # rollback here: rollback would expire ORM instances owned by the
            # caller (e.g. the worker's SyncJob) and break its state updates.
            await self.channel_service.set_sync_state(
                channel_id, last_sync_status="error", last_sync_error=error
            )
            return {
                "channel_id": channel_id,
                "fetched": 0,
                "inserted": 0,
                "updated": 0,
                "last_message_id": last_message_id,
                "status": "error",
            }

        try:
            # Channel metadata from the feed.
            if parsed.title:
                channel.title = parsed.title
            if parsed.avatar_url:
                channel.avatar_url = parsed.avatar_url
            channel.url = f"https://t.me/{username}"
            channel.resolved_at = channel.resolved_at or datetime.now(timezone.utc)
            await self.session.commit()

            items = sorted(parsed.items, key=lambda it: it.message_id)
            fetched = len(items)
            ids = [item.message_id for item in items]
            if ids:
                if min_id and min(ids) > min_id:
                    logger.warning(
                        "Possible gap for channel %s (@%s): fetched ids %s..%s have no id <= "
                        "synced_message_id=%s",
                        channel_id,
                        username,
                        min(ids),
                        max(ids),
                        min_id,
                    )
                last_message_id = max(min_id, max(ids))

            for item in items:
                inserted_count, updated_count = await self._upsert_post(channel_id, item)
                inserted += inserted_count
                updated += updated_count
                await self.session.commit()

            now = datetime.now(timezone.utc)
            await self.channel_service.set_sync_state(
                channel_id,
                last_sync_at=now,
                last_sync_status="ok",
                last_sync_error=None,
                synced_message_id=last_message_id,
            )
            await self._upsert_sync_state(channel_id, fetched, inserted, updated)
        except Exception as exc:
            error = str(exc)[:2000] or exc.__class__.__name__
            logger.exception("Web sync failed for channel %s: %s", channel_id, exc)
            with contextlib.suppress(Exception):
                await self.session.rollback()
            await self.channel_service.set_sync_state(
                channel_id, last_sync_status="error", last_sync_error=error
            )
            return {
                "channel_id": channel_id,
                "fetched": fetched,
                "inserted": inserted,
                "updated": updated,
                "last_message_id": last_message_id,
                "status": "error",
            }
        else:
            return {
                "channel_id": channel_id,
                "fetched": fetched,
                "inserted": inserted,
                "updated": updated,
                "last_message_id": last_message_id,
                "status": "ok",
            }

    async def _upsert_post(self, channel_id: int, item: ParsedPost) -> tuple[int, int]:
        existing = await self.session.get(
            Post, {"channel_id": channel_id, "message_id": item.message_id}
        )
        inserted = 0
        updated = 0

        if existing is None:
            has_photo = any(item.photo_urls)
            has_video = any(video.video_url for video in item.videos)
            initial_media_type = "photo" if has_photo else ("video" if has_video else None)
            post = Post(
                channel_id=channel_id,
                message_id=item.message_id,
                sent_at=item.sent_at,
                content=item.content,
                content_norm=item.content_norm,
                media_type=initial_media_type,
                views=0,
                forwards=0,
                replies=0,
                is_edited=False,
                edited_at=None,
                tg_link=item.tg_link,
            )
            self.session.add(post)
            await self.session.flush()
            self.session.add(
                ReadingState(
                    user_id=1,  # MVP single admin, preserved for compatibility
                    channel_id=channel_id,
                    message_id=item.message_id,
                    is_read=False,
                )
            )
            inserted = 1
        else:
            post = existing
            changed = (
                post.content != item.content
                or post.content_norm != item.content_norm
                or post.tg_link != item.tg_link
            )
            if changed:
                post.content = item.content
                post.content_norm = item.content_norm
                post.tg_link = item.tg_link
                post.is_edited = True
                post.edited_at = datetime.now(timezone.utc)
                updated = 1
            # Preserve read/bookmark state and existing views/forwards/replies.

        await self._sync_photos(post, item)
        return inserted, updated

    async def _sync_photos(self, post: Post, item: ParsedPost) -> None:
        """Sync ordered photo/video media for a web post (name kept for callers)."""
        channel_id = post.channel_id
        message_id = post.message_id
        result = await self.session.execute(
            select(PostMedia)
            .where(PostMedia.channel_id == channel_id, PostMedia.message_id == message_id)
            .order_by(PostMedia.position.asc())
        )
        existing_links = {link.position: link for link in result.scalars().all()}

        media_ids: list[int] = []
        settings = get_settings()
        media_root = Path(settings.media_root)
        media_items: list[_WebMedia] = [
            _WebMedia(kind="photo", url=url) for url in item.photo_urls if url
        ]
        for video in item.videos:
            if video.video_url:
                media_items.append(_WebMedia(kind="video", url=video.video_url, video=video))

        for position, spec in enumerate(media_items):
            url = spec.url
            file_id = f"web:{channel_id}:{message_id}:{position}"
            result_media = await self.session.execute(select(Media).where(Media.file_id == file_id))
            media = result_media.scalar_one_or_none()
            if media is None:
                media = Media(
                    file_id=file_id,
                    original_name=f"{message_id}-{position}",
                    mime_type=None,
                    storage_path="",
                    channel_id=channel_id,
                    source_url=url,
                    width=spec.video.width if spec.video else None,
                    height=spec.video.height if spec.video else None,
                    duration_sec=spec.video.duration_sec if spec.video else None,
                )
                self.session.add(media)
                await self.session.flush()
            else:
                if spec.video is not None:
                    if spec.video.width is not None:
                        media.width = spec.video.width
                    if spec.video.height is not None:
                        media.height = spec.video.height
                    if spec.video.duration_sec is not None:
                        media.duration_sec = spec.video.duration_sec
                # If the post media changed kind at the same position, force a
                # fresh download rather than serving the previously cached file.
                wrong_kind = bool(media.storage_path and media.mime_type) and (
                    (spec.kind == "video" and not media.mime_type.startswith("video/"))
                    or (spec.kind == "photo" and not media.mime_type.startswith("image/"))
                )
                if wrong_kind:
                    media.storage_path = ""
                    media.mime_type = None
                    media.size_bytes = 0
                    media.sha256 = None
                    media.source_url = url
                elif (media.source_url != url and not media.storage_path) or (
                    media.source_url is None
                ):
                    media.source_url = url

            link = existing_links.get(position)
            if link is None:
                link = PostMedia(
                    channel_id=channel_id,
                    message_id=message_id,
                    position=position,
                    media_id=media.id,
                )
                self.session.add(link)
            else:
                link.media_id = media.id
            media_ids.append(media.id)
            await self.session.flush()

            if not settings.media_enabled:
                continue

            disk_path = media_root / media.storage_path if media.storage_path else None
            needs_download = not media.storage_path or disk_path is None or not disk_path.exists()
            if not needs_download:
                continue
            if media.storage_path and disk_path is not None and not disk_path.exists():
                # File vanished from the media volume: retry the download with
                # the fresh CDN URL from this sync (old tokens may have expired).
                media.storage_path = ""
                media.size_bytes = 0
                media.sha256 = None
                media.source_url = url

            source_url = media.source_url or url
            try:
                if spec.kind == "video":
                    downloaded = await download_web_video(
                        source_url,
                        media_root=settings.media_root,
                        channel_id=channel_id,
                        message_id=message_id,
                        position=position,
                    )
                else:
                    downloaded = await download_web_photo(
                        source_url,
                        media_root=settings.media_root,
                        channel_id=channel_id,
                        message_id=message_id,
                        position=position,
                    )
            except Exception as exc:
                # Keep the Media row with an empty storage_path so the next
                # sync retries the download.
                logger.warning(
                    "Web %s download failed for channel=%s message=%s position=%s: %s",
                    spec.kind,
                    channel_id,
                    message_id,
                    position,
                    exc,
                )
                continue

            media.storage_path = downloaded.storage_path
            media.size_bytes = downloaded.size_bytes
            media.mime_type = downloaded.mime_type
            media.sha256 = downloaded.sha256
            media.source_url = source_url

        # Drop links for media that are no longer part of this post.
        for position, link in existing_links.items():
            if position >= len(media_items):
                await self.session.delete(link)

        post.media_type = media_items[0].kind if media_ids else None
        post.media_file_id = media_ids[0] if media_ids else None

    async def _upsert_sync_state(
        self, channel_id: int, fetched: int, inserted: int, updated: int
    ) -> None:
        result = await self.session.execute(
            select(SynchronizationState).where(SynchronizationState.channel_id == channel_id)
        )
        state = result.scalar_one_or_none()
        now = datetime.now(timezone.utc)
        if state is None:
            state = SynchronizationState(
                channel_id=channel_id,
                last_success_at=now,
                messages_fetched=fetched,
                messages_inserted=inserted,
                messages_updated=updated,
            )
            self.session.add(state)
        else:
            state.last_success_at = now
            state.messages_fetched += fetched
            state.messages_inserted += inserted
            state.messages_updated += updated
        await self.session.commit()


# Backwards-friendly alias.
TgfeedSyncService = WebSyncService


async def reconcile_web_channels(
    session_factory,
    channel_ids: list[int],
    limit_per_channel: int = 200,
    concurrency: int = MAX_WEB_CONCURRENCY,
) -> list[dict]:
    """Sync multiple web channels with bounded concurrency and error isolation."""
    if not channel_ids:
        return []
    semaphore = asyncio.Semaphore(max(1, min(concurrency, MAX_WEB_CONCURRENCY)))

    async def run_one(channel_id: int) -> Optional[dict]:
        async with semaphore:
            try:
                async with session_factory() as session:
                    channel = await session.get(Channel, channel_id)
                    if channel is None or not channel.is_enabled:
                        return None
                    return await WebSyncService(session).sync_channel(
                        channel, limit=limit_per_channel
                    )
            except Exception as exc:
                logger.exception("Web reconcile failed for channel %s: %s", channel_id, exc)
                return {
                    "channel_id": channel_id,
                    "fetched": 0,
                    "inserted": 0,
                    "updated": 0,
                    "status": "error",
                }

    results = await asyncio.gather(*(run_one(cid) for cid in channel_ids), return_exceptions=True)
    output = []
    for cid, result in zip(channel_ids, results, strict=True):
        if isinstance(result, Exception):
            logger.error("Web reconcile task error for channel %s: %s", cid, result)
            output.append(
                {
                    "channel_id": cid,
                    "fetched": 0,
                    "inserted": 0,
                    "updated": 0,
                    "status": "error",
                }
            )
        elif result is not None:
            output.append(result)
    return output
