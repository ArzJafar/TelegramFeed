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
- Automatic, bounded discovery via a durable settings marker (runs on startup
  and periodically in the worker; never scans the whole DB every cycle).
"""

import logging
import os
import random
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy import and_, exists, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from telethon import errors as telethon_errors

from app.core.config import get_settings
from app.core.media_policy import DANGEROUS_MIME_TYPES, is_downloadable_mime, normalize_mime
from app.core.runtime_settings import get_effective_setting
from app.models.channel import Channel
from app.models.media import Media
from app.models.media_backfill_job import MediaBackfillJob
from app.models.post import Post
from app.models.setting import ApplicationSetting
from app.telegram.client import telegram_client
from app.telegram.message_normalizer import _extract_media

settings = get_settings()
logger = logging.getLogger("telegramfeed.media_backfill")

# Backfill job lease length (seconds). A worker must finish a job within this
# window or another worker can reclaim it after expiry.
LEASE_SECONDS = 600

# States
STATE_PENDING = "pending"
STATE_PROCESSING = "processing"
STATE_DOWNLOADED = "downloaded"
STATE_FAILED = "failed"
STATE_UNAVAILABLE = "unavailable"
STATE_RETRY_SCHEDULED = "retry_scheduled"

# Strict MIME allowlist is defined in app.core.media_policy. Dangerous active
# content (HTML/SVG/XML/executables) is never downloaded.
DANGEROUS_INLINE_MIMES = DANGEROUS_MIME_TYPES

# Durable settings keys used to mark that automatic discovery has run.
MARKER_LAST_DISCOVERY_AT = "media_backfill_last_discovery_at"
MARKER_DISCOVERY_VERSION = "media_backfill_discovery_version"

# How often the worker re-runs discovery (seconds). Bounded so we never scan
# the whole DB on every polling cycle.
DISCOVERY_INTERVAL_SECONDS = settings.media_backfill_discovery_interval_seconds


class MediaBackfillService:
    def __init__(self, session: AsyncSession):
        self.session = session

    # ------------------------------------------------------------------
    # Durable discovery marker (settings table)
    # ------------------------------------------------------------------

    async def _get_marker(self, key: str) -> Optional[str]:
        result = await self.session.execute(
            select(ApplicationSetting).where(ApplicationSetting.key == key)
        )
        row = result.scalar_one_or_none()
        return row.value if row else None

    async def _set_marker(self, key: str, value: str, description: Optional[str] = None) -> None:
        result = await self.session.execute(
            select(ApplicationSetting).where(ApplicationSetting.key == key)
        )
        row = result.scalar_one_or_none()
        if row:
            row.value = value
            if description is not None:
                row.description = description
        else:
            row = ApplicationSetting(key=key, value=value, description=description)
            self.session.add(row)
        await self.session.commit()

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
        existing_job = exists().where(
            and_(
                MediaBackfillJob.channel_id == Post.channel_id,
                MediaBackfillJob.post_message_id == Post.message_id,
            )
        )
        query = (
            select(Post.channel_id, Post.message_id)
            .where(Post.media_type.is_not(None))
            .where(Post.media_file_id.is_(None))
            .where(Post.channel_id.not_in(select(Channel.id).where(Channel.source == "web")))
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
                    max_attempts=settings.media_backfill_max_attempts,
                    created_at=now,
                )
            )
            created += 1

        if created:
            await self.session.commit()
        return created

    async def auto_discover(
        self,
        interval_seconds: int = DISCOVERY_INTERVAL_SECONDS,
        limit: int = settings.media_backfill_batch_size,
    ) -> int:
        """Run discovery if due, governed by a durable settings marker.

        Idempotent and bounded: only creates jobs for posts that do not already
        have a backfill job, and only when the discovery interval has elapsed.
        Returns the number of newly created jobs.
        """
        now = datetime.now(timezone.utc)
        last = await self._get_marker(MARKER_LAST_DISCOVERY_AT)
        due = True
        if last:
            try:
                last_dt = datetime.fromisoformat(last)
                if (now - last_dt).total_seconds() < interval_seconds:
                    due = False
            except ValueError:
                due = True

        if not due:
            logger.debug(
                "Media backfill auto-discovery not yet due (interval=%ss)", interval_seconds
            )
            return 0

        logger.info("Media backfill auto-discovery started")
        created = await self.discover_needing_backfill(limit=limit)
        await self._set_marker(
            MARKER_LAST_DISCOVERY_AT,
            now.isoformat(),
            "Last automatic media backfill discovery run",
        )
        if created:
            ver = await self._get_marker(MARKER_DISCOVERY_VERSION)
            next_ver = (int(ver) + 1) if (ver and ver.isdigit()) else 1
            await self._set_marker(
                MARKER_DISCOVERY_VERSION,
                str(next_ver),
                "Media backfill auto-discovery version (increments when a pass finds work)",
            )
            logger.info("Media backfill auto-discovery completed: %d new job(s)", created)
        else:
            logger.info("Media backfill auto-discovery completed: no new jobs")
        return created

    async def has_pending_jobs(self) -> bool:
        """Return True if any backfill job is due now.

        Future retry_scheduled jobs (run_after in the future) and active
        processing leases are not considered immediately due, preventing tight
        reschedule loops while still letting the worker wake up when due.
        """
        now = datetime.now(timezone.utc)
        due_retry = and_(
            MediaBackfillJob.status.in_([STATE_PENDING, STATE_RETRY_SCHEDULED]),
            or_(MediaBackfillJob.run_after.is_(None), MediaBackfillJob.run_after <= now),
            or_(MediaBackfillJob.lease_until.is_(None), MediaBackfillJob.lease_until <= now),
        )
        stale_processing = and_(
            MediaBackfillJob.status == STATE_PROCESSING,
            or_(MediaBackfillJob.lease_until.is_(None), MediaBackfillJob.lease_until <= now),
        )
        result = await self.session.execute(
            select(MediaBackfillJob.id).where(or_(due_retry, stale_processing)).limit(1)
        )
        return result.scalar_one_or_none() is not None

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
        if getattr(channel, "source", None) == "web":
            await self._mark_terminal(
                job, STATE_UNAVAILABLE, "web channel photos are handled by tgfeed sync"
            )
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
            logger.warning(
                "Media backfill FloodWait for channel %s message %s: retry after %ss",
                job.channel_id,
                job.post_message_id,
                wait,
            )
            await self._mark_retry(job, f"FloodWait: retry after {wait}s", run_after=flood_until)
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
                seconds=self._backoff_seconds(job.attempts)
            )
            await self._mark_retry(job, msg, run_after=run_after)
            return STATE_RETRY_SCHEDULED

    def _backoff_seconds(self, attempts: int) -> int:
        """Exponential backoff with jitter, clamped to the configured max.

        Jitter (full: random in [0, base*2^attempts]) prevents thundering herds
        when many jobs recover after a FloodWait or worker restart.
        """
        base = settings.media_backoff_base_seconds
        cap = settings.media_backoff_max_seconds
        backoff = min(base * (2 ** max(attempts - 1, 0)), cap)
        jitter = random.uniform(0, backoff)
        return int(min(backoff + jitter, cap))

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
            await self._mark_terminal(job, STATE_UNAVAILABLE, "Telegram message has no media")
            return STATE_UNAVAILABLE

        # Normalize media metadata from the live message.
        media_info = _extract_media(msg)
        if not media_info or not media_info.get("file_id"):
            await self._mark_terminal(job, STATE_UNAVAILABLE, "no media metadata extracted")
            return STATE_UNAVAILABLE

        media_type = media_info.get("media_type")
        mime_type = normalize_mime(media_info.get("mime_type"))
        file_id = media_info["file_id"]

        # Never download dangerous active types (HTML/SVG/XML/executables).
        if mime_type in DANGEROUS_INLINE_MIMES:
            await self._mark_terminal(
                job, STATE_UNAVAILABLE, f"unsafe media type not downloaded: {mime_type}"
            )
            return STATE_UNAVAILABLE

        # Strict allowlist validation before downloading.
        if not is_downloadable_mime(mime_type):
            await self._mark_terminal(
                job, STATE_UNAVAILABLE, f"unsupported media type: {mime_type or media_type}"
            )
            return STATE_UNAVAILABLE

        # Refuse oversized media before downloading anything to disk.
        max_size_mb = get_effective_setting("media_max_size_mb")
        max_bytes = max_size_mb * 1024 * 1024
        size_hint = media_info.get("size_bytes")
        if isinstance(size_hint, int) and size_hint > max_bytes:
            await self._mark_terminal(
                job,
                STATE_UNAVAILABLE,
                f"media exceeds size limit ({max_size_mb}MB)",
            )
            return STATE_UNAVAILABLE

        # Check for an existing Media record (dedup by Telegram file_id, not PK).
        media = await self._get_media_by_file_id(file_id)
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

        # Skip re-download if file already stored AND present on disk.
        if media.storage_path:
            disk_path = Path(settings.media_root) / media.storage_path
            if disk_path.exists():
                await self._mark_downloaded(job, media.id)
                return STATE_DOWNLOADED
            # File missing from disk: reset storage and re-download.
            logger.warning(
                "Media file missing from disk, re-downloading: %s",
                media.storage_path,
            )
            media.storage_path = ""
            media.size_bytes = 0

        # Download the media file (outside any long transaction). Write to a
        # temporary file in the same directory, then atomically replace so a
        # crash or worker restart never leaves a partially-written file exposed.
        media_dir = Path(settings.media_root) / str(channel.id)
        media_dir.mkdir(parents=True, exist_ok=True)

        ext = (mime_type.split("/")[-1] or "bin")[:10]
        dest = media_dir / f"{job.post_message_id}.{ext}"
        tmp_dest = media_dir / f".{job.post_message_id}.{ext}.tmp"
        try:
            await client.download_media(msg.media, file=str(tmp_dest))
            os.replace(tmp_dest, dest)
        except Exception:
            tmp_dest.unlink(missing_ok=True)
            raise

        size = dest.stat().st_size if dest.exists() else 0
        if size > max_bytes:
            dest.unlink(missing_ok=True)
            await self._mark_terminal(
                job,
                STATE_UNAVAILABLE,
                f"media exceeds size limit ({max_size_mb}MB)",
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

    async def _get_media_by_file_id(self, file_id: str) -> Optional[Media]:
        """Look up a Media record by its Telegram file_id (unique), not by PK."""
        result = await self.session.execute(select(Media).where(Media.file_id == file_id))
        return result.scalar_one_or_none()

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

    async def _mark_retry(self, job: MediaBackfillJob, error: str, run_after: datetime) -> None:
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
            select(MediaBackfillJob.status, func.count(MediaBackfillJob.id)).group_by(
                MediaBackfillJob.status
            )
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
            select(MediaBackfillJob).order_by(MediaBackfillJob.created_at.desc()).limit(limit)
        )
        return result.scalars().all()
