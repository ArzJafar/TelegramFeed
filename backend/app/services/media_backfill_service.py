"""Historical media backfill service.

Resumable, idempotent, lease-aware recovery of media for historical posts
that have `media_type` set but no `media_file_id` link. Follows ADR-0001.

Key guarantees:
- Does not reset channel sync cursors (synced_message_id untouched).
- Does not perform a destructive full channel resync.
- Job-level locking prevents duplicate workers processing the same item.
- DB transactions are never held open during Telegram downloads.
- Idempotent: a job already processed (downloaded/unavailable) is skipped.
- Distinguishes temporary vs permanent failures for retry policy.
"""

import logging
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from telethon import errors as telethon_errors

from app.core.config import get_settings
from app.models.channel import Channel
from app.models.media import Media
from app.models.media_backfill_job import MediaBackfillJob
from app.models.post import Post
from app.telegram.client import telegram_client
from app.telegram.message_normalizer import _extract_media

settings = get_settings()
logger = logging.getLogger(__name__)

# Backfill job lease length (seconds). A worker must finish a job within this
# window or another worker can reclaim it after expiry.
LEASE_SECONDS = 600

# Maximum consecutive attempts before a job is considered permanently failed.
DEFAULT_MAX_ATTEMPTS = 5

# States
STATE_PENDING = "pending"
STATE_PROCESSING = "processing"
STATE_DOWNLOADED = "downloaded"
STATE_FAILED = "failed"
STATE_UNAVAILABLE = "unavailable"
STATE_RETRY_SCHEDULED = "retry_scheduled"

# MIME prefixes we are willing to download.
DOWNLOADABLE_MIME_PREFIXES = ("image/", "video/", "audio/")


class MediaBackfillService:
    def __init__(self, session: AsyncSession):
        self.session = session

    # ------------------------------------------------------------------
    # Discovery: find historical posts needing media recovery
    # ------------------------------------------------------------------

    async def discover_needing_backfill(
        self, channel_id: Optional[int] = None, limit: int = 100
    ) -> int:
        """Create backfill jobs for posts with media but no media link.

        Idempotent: existing jobs for the same (channel_id, post_message_id)
        are not duplicated. Returns the number of newly created jobs.
        """
        from sqlalchemy import exists

        existing_job = exists().where(and_(
            MediaBackfillJob.channel_id == Post.channel_id,
            MediaBackfillJob.post_message_id == Post.message_id,
        ))
        query = (
            select(Post.channel_id, Post.message_id)
            .where(Post.media_type.is_not(None))
            .where(Post.media_file_id.is_(None))
            .where(~existing_job)
            .order_by(Post.sent_at.asc())
        )
        if channel_id is not None:
            query = query.where(Post.channel_id == channel_id)
        query = query.limit(limit)

        result = await self.session.execute(query)
        rows = result.all()

        now = datetime.now(timezone.utc)
        created = 0
        for channel_id_val, message_id in rows:
            self.session.add(
                MediaBackfillJob(
                    channel_id=channel_id_val,
                    post_message_id=message_id,
                    status=STATE_PENDING,
                    max_attempts=DEFAULT_MAX_ATTEMPTS,
                    created_at=now,
                )
            )
            created += 1

        if created:
            await self.session.commit()
        return created

    # ------------------------------------------------------------------
    # Job claiming with lease (concurrency control)
    # ------------------------------------------------------------------

    async def claim_due_job(self) -> Optional[MediaBackfillJob]:
        """Atomically claim the oldest due pending/retry_scheduled job.

        Returns the claimed job or None if none is due. Sets status to
        processing, assigns a lease, and records started_at.
        """
        now = datetime.now(timezone.utc)
        result = await self.session.execute(
            select(MediaBackfillJob)
            .where(
                MediaBackfillJob.status.in_([STATE_PENDING, STATE_RETRY_SCHEDULED]),
                or_(
                    MediaBackfillJob.run_after.is_(None),
                    MediaBackfillJob.run_after <= now,
                ),
                or_(
                    MediaBackfillJob.lease_until.is_(None),
                    MediaBackfillJob.lease_until <= now,
                ),
            )
            .order_by(MediaBackfillJob.created_at.asc())
            .limit(1)
        )
        job = result.scalars().first()
        if job is None:
            return None

        # Capture attempts before the SQL update increments it in the DB,
        # otherwise reading job.attempts after commit reflects the new value.
        current_attempts = job.attempts

        lease_owner = str(uuid.uuid4())
        lease_until = now + timedelta(seconds=LEASE_SECONDS)
        upd = await self.session.execute(
            update(MediaBackfillJob)
            .where(
                MediaBackfillJob.id == job.id,
                MediaBackfillJob.status.in_([STATE_PENDING, STATE_RETRY_SCHEDULED]),
            )
            .values(
                status=STATE_PROCESSING,
                started_at=now,
                lease_until=lease_until,
                lease_owner=lease_owner,
                attempts=(MediaBackfillJob.attempts + 1),
                error=None,
            )
        )
        await self.session.commit()
        if upd.rowcount == 0:
            return None

        job.status = STATE_PROCESSING
        job.started_at = now
        job.lease_until = lease_until
        job.lease_owner = lease_owner
        job.attempts = (current_attempts or 0) + 1
        job.error = None
        return job

    async def recover_stale_leases(self) -> int:
        """Reset processing jobs whose lease expired back to pending."""
        now = datetime.now(timezone.utc)
        result = await self.session.execute(
            update(MediaBackfillJob)
            .where(
                MediaBackfillJob.status == STATE_PROCESSING,
                or_(
                    MediaBackfillJob.lease_until.is_(None),
                    MediaBackfillJob.lease_until <= now,
                ),
            )
            .values(status=STATE_PENDING, lease_until=None, lease_owner=None)
        )
        await self.session.commit()
        return result.rowcount or 0

    # ------------------------------------------------------------------
    # Processing a single job
    # ------------------------------------------------------------------

    async def process_job(self, job: MediaBackfillJob) -> str:
        """Process a single backfill job. Returns the final state."""
        # Load the post and channel in this short transaction.
        post = await self.session.get(
            Post, {"channel_id": job.channel_id, "message_id": job.post_message_id}
        )
        if post is None:
            await self._mark_terminal(job, STATE_UNAVAILABLE, "post not found")
            return STATE_UNAVAILABLE

        channel = await self.session.get(Channel, job.channel_id)
        if channel is None:
            await self._mark_terminal(job, STATE_UNAVAILABLE, "channel not found")
            return STATE_UNAVAILABLE

        # Telegram identity for resolving the channel.
        telegram_identity = channel.username or channel.telegram_id
        if telegram_identity is None:
            await self._mark_terminal(
                job, STATE_UNAVAILABLE, "channel not resolvable (no telegram_id/username)"
            )
            return STATE_UNAVAILABLE

        # Commit the short transaction before the long download.
        await self.session.commit()

        try:
            return await self._download_and_link(job, post, channel, telegram_identity)
        except telethon_errors.FloodWaitError as exc:
            wait = min(exc.seconds, 86400)
            flood_until = datetime.now(timezone.utc) + timedelta(seconds=wait)
            await self._mark_retry(
                job, f"FloodWait: retry after {wait}s", run_after=flood_until
            )
            return STATE_RETRY_SCHEDULED
        except telethon_errors.MessageNotModifiedError:
            await self._mark_terminal(job, STATE_UNAVAILABLE, "message not modified")
            return STATE_UNAVAILABLE
        except Exception as exc:
            msg = str(exc)[:1000]
            logger.warning(
                "Media backfill failed for channel %s message %s: %s",
                job.channel_id,
                job.post_message_id,
                msg,
            )
            if job.attempts >= job.max_attempts:
                await self._mark_terminal(job, STATE_FAILED, msg)
                return STATE_FAILED
            run_after = datetime.now(timezone.utc) + timedelta(
                seconds=min(5 * (2 ** max(job.attempts - 1, 0)), 3600)
            )
            await self._mark_retry(job, msg, run_after=run_after)
            return STATE_RETRY_SCHEDULED

    async def _download_and_link(
        self,
        job: MediaBackfillJob,
        post: Post,
        channel: Channel,
        telegram_identity: str,
    ) -> str:
        """Fetch the Telegram message, download media, link to post."""
        client = await telegram_client.get_client()

        entity = await client.get_entity(telegram_identity)
        message = await client.get_messages(entity, ids=job.post_message_id)
        msg = message[0] if isinstance(message, list) and message else message
        if isinstance(msg, list):
            msg = msg[0] if msg else None

        if msg is None:
            await self._mark_terminal(
                job, STATE_UNAVAILABLE, "Telegram message no longer available"
            )
            return STATE_UNAVAILABLE

        if msg.media is None:
            await self._mark_terminal(
                job, STATE_UNAVAILABLE, "Telegram message has no media"
            )
            return STATE_UNAVAILABLE

        # Normalize media metadata from the live message.
        media_info = _extract_media(msg)
        if not media_info or not media_info.get("file_id"):
            await self._mark_terminal(
                job, STATE_UNAVAILABLE, "no media metadata extracted"
            )
            return STATE_UNAVAILABLE

        media_type = media_info.get("media_type")
        mime_type = media_info.get("mime_type") or ""
        file_id = media_info["file_id"]

        # Validate MIME type before downloading.
        if not mime_type.startswith(DOWNLOADABLE_MIME_PREFIXES):
            await self._mark_terminal(
                job, STATE_UNAVAILABLE, f"unsupported media type: {mime_type or media_type}"
            )
            return STATE_UNAVAILABLE

        # Check for an existing Media record (dedup by file_id).
        media = await self.session.get(Media, file_id)
        if media is None:
            media = Media(
                file_id=file_id,
                original_name=media_info.get("original_name"),
                mime_type=mime_type or None,
                storage_path="",
                channel_id=channel.id,
            )
            self.session.add(media)
            await self.session.flush()
        post.media_file_id = media.id

        # Skip re-download if file already stored.
        if media.storage_path:
            await self._mark_downloaded(job, media.id)
            return STATE_DOWNLOADED

        # Download the media file (outside any long transaction).
        media_dir = Path(settings.media_root) / str(channel.id)
        media_dir.mkdir(parents=True, exist_ok=True)

        ext = (mime_type.split("/")[-1] or "bin")[:10]
        dest = media_dir / f"{job.post_message_id}.{ext}"
        await client.download_media(msg.media, file=str(dest))

        size = dest.stat().st_size if dest.exists() else 0
        if size > settings.media_max_size_mb * 1024 * 1024:
            dest.unlink(missing_ok=True)
            await self._mark_terminal(
                job,
                STATE_UNAVAILABLE,
                f"media exceeds size limit ({settings.media_max_size_mb}MB)",
            )
            return STATE_UNAVAILABLE

        # Update media record and link (short transaction).
        media.storage_path = str(dest.relative_to(settings.media_root))
        media.size_bytes = size
        media.mime_type = mime_type
        media.width = media_info.get("width")
        media.height = media_info.get("height")
        media.duration_sec = media_info.get("duration_sec")

        await self._mark_downloaded(job, media.id)
        return STATE_DOWNLOADED

    # ------------------------------------------------------------------
    # Terminal / retry state transitions
    # ------------------------------------------------------------------

    async def _mark_downloaded(self, job: MediaBackfillJob, media_id: int) -> None:
        now = datetime.now(timezone.utc)
        await self.session.execute(
            update(MediaBackfillJob)
            .where(MediaBackfillJob.id == job.id)
            .values(
                status=STATE_DOWNLOADED,
                finished_at=now,
                lease_until=None,
                lease_owner=None,
                media_id=media_id,
            )
        )
        await self.session.commit()
        job.status = STATE_DOWNLOADED
        job.finished_at = now
        job.media_id = media_id

    async def _mark_terminal(self, job: MediaBackfillJob, status: str, error: str) -> None:
        now = datetime.now(timezone.utc)
        await self.session.execute(
            update(MediaBackfillJob)
            .where(MediaBackfillJob.id == job.id)
            .values(
                status=status,
                error=error[:1000],
                finished_at=now,
                lease_until=None,
                lease_owner=None,
            )
        )
        await self.session.commit()
        job.status = status
        job.error = error[:1000]
        job.finished_at = now

    async def _mark_retry(
        self, job: MediaBackfillJob, error: str, run_after: datetime
    ) -> None:
        await self.session.execute(
            update(MediaBackfillJob)
            .where(MediaBackfillJob.id == job.id)
            .values(
                status=STATE_RETRY_SCHEDULED,
                error=error[:1000],
                run_after=run_after,
                lease_until=None,
                lease_owner=None,
            )
        )
        await self.session.commit()
        job.status = STATE_RETRY_SCHEDULED
        job.error = error[:1000]
        job.run_after = run_after

    # ------------------------------------------------------------------
    # Status / stats
    # ------------------------------------------------------------------

    async def get_stats(self) -> dict:
        """Return aggregate backfill statistics by state."""
        result = await self.session.execute(
            select(MediaBackfillJob.status, func.count(MediaBackfillJob.id))
            .group_by(MediaBackfillJob.status)
        )
        counts = {row[0]: row[1] for row in result.all()}
        total = sum(counts.values())
        return {
            "total": total,
            "pending": counts.get(STATE_PENDING, 0),
            "processing": counts.get(STATE_PROCESSING, 0),
            "downloaded": counts.get(STATE_DOWNLOADED, 0),
            "failed": counts.get(STATE_FAILED, 0),
            "unavailable": counts.get(STATE_UNAVAILABLE, 0),
            "retry_scheduled": counts.get(STATE_RETRY_SCHEDULED, 0),
            "retryable": counts.get(STATE_FAILED, 0) + counts.get(STATE_RETRY_SCHEDULED, 0),
        }

    async def get_recent_jobs(self, limit: int = 50) -> list:
        result = await self.session.execute(
            select(MediaBackfillJob)
            .order_by(MediaBackfillJob.created_at.desc())
            .limit(limit)
        )
        return result.scalars().all()
