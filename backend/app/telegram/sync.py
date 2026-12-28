"""Message synchronization logic.

Runs in the worker process. Owns the single Telethon connection.
Handles initial backfill, continuous incremental sync, reconciliation,
duplicate prevention, edited-message updates, grouped media, and FloodWait.
"""

import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from telethon import errors

from app.core.config import get_settings
from app.core.media_policy import is_downloadable_mime, normalize_mime
from app.models.channel import Channel
from app.models.media import Media
from app.models.post import Post
from app.models.reading_state import ReadingState
from app.models.sync_state import SynchronizationState
from app.services.channel_service import ChannelService
from app.telegram.client import telegram_client
from app.telegram.message_normalizer import normalize_message
from app.tgfeed.sync import reconcile_web_channels

settings = get_settings()
logger = logging.getLogger(__name__)

# Backwards-compatible constant; actual policy comes from app.core.media_policy.
ALLOWED_MIME_PREFIXES = ("image/", "video/", "audio/", "application/")


class SyncService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.channel_service = ChannelService(session)
        self._sync_lock = asyncio.Lock()

    async def sync_channel(self, channel: Channel, limit: Optional[int] = None) -> dict:
        """Synchronize a single channel. Returns stats dict."""
        async with self._sync_lock:
            return await self._sync_channel(channel, limit=limit)

    async def _sync_channel(self, channel: Channel, limit: Optional[int] = None) -> dict:
        await telegram_client.require_config("sync")
        client = await telegram_client.get_client()

        limit = limit or channel.sync_history_limit or settings.sync_history_limit

        # Resolve entity via telegram_id/username (never the surrogate id).
        telegram_identity = channel.username or channel.telegram_id
        if telegram_identity is None:
            logger.error(
                "Channel not resolvable: no telegram_id/username (channel_id=%s)", channel.id
            )
            await self.channel_service.set_sync_state(
                channel.id, last_sync_status="error", last_sync_error="unresolved channel"
            )
            return {
                "channel_id": channel.id,
                "fetched": 0,
                "inserted": 0,
                "updated": 0,
                "status": "error",
            }
        try:
            entity = await client.get_entity(telegram_identity)
        except ValueError as exc:
            logger.error("Channel not resolvable: %s (channel_id=%s)", exc, channel.id)
            await self.channel_service.set_sync_state(
                channel.id, last_sync_status="error", last_sync_error=str(exc)
            )
            return {
                "channel_id": channel.id,
                "fetched": 0,
                "inserted": 0,
                "updated": 0,
                "status": "error",
            }

        # Update channel metadata
        channel.title = getattr(entity, "title", channel.title) or channel.title
        channel.username = getattr(entity, "username", channel.username)
        channel.url = f"https://t.me/{channel.username}" if channel.username else channel.url
        channel.telegram_id = getattr(entity, "id", None)
        if channel.telegram_id is not None and channel.telegram_id > 0:
            channel.telegram_id = int(f"-100{channel.telegram_id}")
        channel.resolved_at = datetime.now(timezone.utc)
        await self.session.commit()

        min_id = channel.synced_message_id or 0
        inserted = 0
        updated = 0
        fetched = 0
        last_message_id = min_id

        try:
            async for message in client.iter_messages(
                entity,
                limit=limit,
                min_id=min_id,
                wait_time=2,
            ):
                fetched += 1
                result = normalize_message(
                    message,
                    channel.id,
                    telegram_id=channel.telegram_id,
                    username=channel.username,
                )
                post_data = result["post"]
                media_data = result["media"]
                last_message_id = max(last_message_id, post_data["message_id"])

                existing = await self.session.get(
                    Post,
                    {"channel_id": post_data["channel_id"], "message_id": post_data["message_id"]},
                )
                if existing is None:
                    post = Post(**post_data)
                    self.session.add(post)
                    # default reading state unread
                    self.session.add(
                        ReadingState(
                            user_id=1,  # MVP single admin
                            channel_id=post_data["channel_id"],
                            message_id=post_data["message_id"],
                            is_read=False,
                        )
                    )
                    # link media and download it
                    if media_data and media_data.get("file_id"):
                        await self._upsert_media_reference(post, media_data, channel.id)
                        await self._ensure_media_file(
                            post,
                            media_data,
                            channel.id,
                            telegram_identity=channel.username or channel.telegram_id,
                        )
                    inserted += 1
                else:
                    # Update edited messages only if changed
                    for key, value in post_data.items():
                        if key in ("channel_id", "message_id"):
                            continue
                        setattr(existing, key, value)
                    existing.is_edited = bool(post_data["is_edited"])
                    updated += 1

                    # handle media upsert reference
                    if media_data and media_data.get("file_id"):
                        await self._upsert_media_reference(existing, media_data, channel.id)
                        await self._ensure_media_file(
                            existing,
                            media_data,
                            channel.id,
                            telegram_identity=channel.username or channel.telegram_id,
                        )

                # Periodic flush to avoid huge transaction
                if fetched % 50 == 0:
                    await self.session.commit()

        except errors.FloodWaitError as exc:
            wait = exc.seconds
            flood_until = datetime.now(timezone.utc) + timedelta(seconds=min(wait, 86400))
            logger.warning("FloodWait: channel %s deferred until %s", channel.id, flood_until)
            await self._mark_rate_limited(channel.id, flood_until, f"FloodWait: wait {wait}s")
            return {
                "channel_id": channel.id,
                "fetched": fetched,
                "inserted": inserted,
                "updated": updated,
                "last_message_id": last_message_id,
                "status": "rate_limited",
                "flood_wait_until": flood_until,
            }
        except Exception as exc:
            logger.exception("Sync failed for channel %s: %s", channel.id, exc)
            await self.channel_service.set_sync_state(
                channel.id, last_sync_status="error", last_sync_error=str(exc)
            )
            return {
                "channel_id": channel.id,
                "fetched": fetched,
                "inserted": inserted,
                "updated": updated,
                "last_message_id": last_message_id,
                "status": "error",
            }

        await self.session.commit()

        # Update channel sync state
        await self.channel_service.set_sync_state(
            channel.id,
            last_sync_at=datetime.now(timezone.utc),
            last_sync_status="ok",
            last_sync_error=None,
            synced_message_id=last_message_id if last_message_id > min_id else min_id,
        )

        # Upsert synchronization state row
        await self._upsert_sync_state(channel.id, fetched, inserted, updated)

        return {
            "channel_id": channel.id,
            "fetched": fetched,
            "inserted": inserted,
            "updated": updated,
            "last_message_id": last_message_id,
            "status": "ok",
        }

    async def _upsert_media_reference(self, post: Post, data: dict, channel_id: int) -> None:
        media = await self._get_media_by_file_id(data["file_id"])
        if media is None:
            media = Media(
                file_id=data["file_id"],
                original_name=data.get("original_name"),
                mime_type=data.get("mime_type"),
                storage_path="",  # filled when file downloaded
                channel_id=channel_id,
            )
            self.session.add(media)
            await self.session.flush()
        post.media_file_id = media.id

    async def _get_media_by_file_id(self, file_id: str) -> Optional[Media]:
        """Look up a Media record by its Telegram file_id (unique), not by PK."""
        result = await self.session.execute(select(Media).where(Media.file_id == file_id))
        return result.scalar_one_or_none()

    async def _ensure_media_file(
        self, post: Post, data: dict, channel_id: int, telegram_identity: Optional[str] = None
    ) -> None:
        """Download media to disk (if enabled) and record metadata.

        Respects media_enabled and the size limit. Does not download huge files.
        """
        if not settings.media_enabled or not data.get("media_type") or not data.get("file_id"):
            return
        mime = normalize_mime(data.get("mime_type"))
        if not is_downloadable_mime(mime):
            return
        media = await self.session.get(Media, post.media_file_id) if post.media_file_id else None
        if media is None:
            media = Media(
                file_id=data["file_id"],
                original_name=data.get("original_name"),
                mime_type=mime or None,
                storage_path="",
                channel_id=channel_id,
            )
            self.session.add(media)
            await self.session.flush()
            post.media_file_id = media.id
        # Skip download if already stored
        if media.storage_path:
            return
        if telegram_identity is None:
            logger.warning(
                "Cannot download media: no telegram identity (channel_id=%s)", channel_id
            )
            return
        try:
            client = await telegram_client.get_client()
            entity = await client.get_entity(telegram_identity)
            message = await client.get_messages(entity, ids=data["message_id"])
            if not message:
                return
            msg = message[0] if isinstance(message, list) else message
            if not msg or not msg.media:
                return
            media_root = Path(settings.media_root)
            media_dir = media_root / str(channel_id)
            media_dir.mkdir(parents=True, exist_ok=True)
            ext = (mime.split("/")[-1] or "bin")[:10]
            dest = media_dir / f"{data['message_id']}.{ext}"
            tmp_dest = media_dir / f".{data['message_id']}.{ext}.tmp"
            try:
                await client.download_media(msg.media, file=str(tmp_dest))
                os.replace(tmp_dest, dest)
            except Exception:
                tmp_dest.unlink(missing_ok=True)
                raise
            size = dest.stat().st_size if dest.exists() else 0
            if size > settings.media_max_size_mb * 1024 * 1024:
                # Too large: remove and skip storing
                dest.unlink(missing_ok=True)
                return
            media.storage_path = str(dest.relative_to(media_root))
            media.size_bytes = size
            media.mime_type = mime
            await self.session.commit()
        except Exception as exc:
            logger.warning(
                "Media download failed for %s/%s: %s", channel_id, data["message_id"], exc
            )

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

    async def _mark_rate_limited(self, channel_id: int, flood_until: datetime, error: str) -> None:
        result = await self.session.execute(
            select(SynchronizationState).where(SynchronizationState.channel_id == channel_id)
        )
        state = result.scalar_one_or_none()
        now = datetime.now(timezone.utc)
        if state is None:
            state = SynchronizationState(
                channel_id=channel_id,
                last_attempt_at=now,
                last_sync_status="rate_limited",
                last_error=error,
                flood_wait_until=flood_until,
                error_count=1,
            )
            self.session.add(state)
        else:
            state.last_attempt_at = now
            state.last_sync_status = "rate_limited"
            state.last_error = error
            state.flood_wait_until = flood_until
            state.error_count = (state.error_count or 0) + 1
        await self.session.commit()

    async def reconcile_all(self, limit_per_channel: int = 200) -> dict:
        """Reconcile all enabled channels, dispatching by channel.source.

        MTProto channels continue through Telethon. Web channels use the tgfeed
        RSS path, with bounded concurrency (<=3) and isolated failures.
        """
        result = await self.session.execute(select(Channel).where(Channel.is_enabled.is_(True)))
        channels = result.scalars().all()
        total_inserted = 0
        total_updated = 0

        mtproto_channels = [
            channel
            for channel in channels
            if (getattr(channel, "source", None) or "mtproto") != "web"
        ]
        web_channels = [channel for channel in channels if channel.source == "web"]

        for channel in mtproto_channels:
            stats = await self.sync_channel(channel, limit=limit_per_channel)
            total_inserted += stats.get("inserted", 0)
            total_updated += stats.get("updated", 0)

        if web_channels:
            bind = self.session.bind
            can_use_separate_sessions = isinstance(bind, AsyncEngine)
            if can_use_separate_sessions and bind.dialect.name == "sqlite":
                db_name = getattr(bind.url, "database", None)
                if not db_name or db_name == ":memory:":
                    can_use_separate_sessions = False
            if can_use_separate_sessions:
                factory = async_sessionmaker(bind, class_=AsyncSession, expire_on_commit=False)
                stats_list = await reconcile_web_channels(
                    factory,
                    [channel.id for channel in web_channels],
                    limit_per_channel=limit_per_channel,
                )
            else:
                from app.tgfeed.sync import WebSyncService

                stats_list = []
                for channel in web_channels:
                    stats_list.append(
                        await WebSyncService(self.session).sync_channel(
                            channel, limit=limit_per_channel
                        )
                    )
            for stats in stats_list:
                total_inserted += stats.get("inserted", 0)
                total_updated += stats.get("updated", 0)

        return {
            "channels": len(channels),
            "inserted": total_inserted,
            "updated": total_updated,
            "status": "ok",
        }
