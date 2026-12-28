"""Background worker entrypoint.

Owns the single Telethon connection. Polls sync_jobs, claims due jobs with a
lease, runs them through TelegramSyncService, and handles retries/backoff,
FloodWait deferral, and stale-lease recovery. Also schedules due auto-sync
jobs for sync_auto channels.
"""

import asyncio
import contextlib
import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select, update

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.logging import setup_logging
from app.core.runtime_settings import get_effective_setting
from app.models.channel import Channel
from app.models.sync_job import SyncJob
from app.services.media_backfill_service import MediaBackfillService
from app.services.setting_service import SettingService
from app.services.sync_service import SyncService
from app.telegram.sync import SyncService as TelegramSyncService
from app.tgfeed.sync import WebSyncService

settings = get_settings()
logger = logging.getLogger("telegramfeed.worker")

LEASE_SECONDS = 600  # job lease length
BACKOFF_BASE_SECONDS = 5
RECONCILE_EVERY_SECONDS = 60 * 60  # periodic full reconcile
BACKFILL_DISCOVERY_INTERVAL_SECONDS = 10 * 60  # bounded media backfill discovery


def _backoff_seconds(attempts: int) -> int:
    return min(BACKOFF_BASE_SECONDS * (2 ** max(attempts - 1, 0)), 3600)


async def _recover_stale_leases(session) -> int:
    """Reset running jobs whose lease expired back to pending."""
    now = datetime.now(timezone.utc)
    result = await session.execute(
        update(SyncJob)
        .where(
            SyncJob.status == "running",
            or_(SyncJob.lease_until.is_(None), SyncJob.lease_until <= now),
        )
        .values(status="pending", lease_until=None, lease_owner=None, started_at=None)
    )
    await session.commit()
    return result.rowcount or 0


async def _claim_due_job(session):
    """Atomically claim the oldest due pending job. Returns the job or None."""
    now = datetime.now(timezone.utc)
    result = await session.execute(
        select(SyncJob)
        .where(
            SyncJob.status == "pending",
            or_(SyncJob.run_after.is_(None), SyncJob.run_after <= now),
            or_(SyncJob.lease_until.is_(None), SyncJob.lease_until <= now),
        )
        .order_by(SyncJob.created_at.asc())
        .limit(1)
    )
    job = result.scalars().first()
    if job is None:
        return None
    # Re-claim only if still pending (another worker may have taken it).
    lease_owner = str(uuid.uuid4())
    lease_until = now + timedelta(seconds=LEASE_SECONDS)
    upd = await session.execute(
        update(SyncJob)
        .where(SyncJob.id == job.id, SyncJob.status == "pending")
        .values(
            status="running",
            started_at=now,
            lease_until=lease_until,
            lease_owner=lease_owner,
            attempts=(SyncJob.attempts + 1),
        )
    )
    await session.commit()
    if upd.rowcount == 0:
        return None
    job.status = "running"
    job.started_at = now
    job.lease_until = lease_until
    job.lease_owner = lease_owner
    job.attempts = (job.attempts or 0) + 1
    return job


async def _enqueue_auto_sync(session, now: datetime) -> int:
    """Enqueue a sync job for each due sync_auto channel that has no pending/running job."""
    result = await session.execute(
        select(Channel).where(Channel.is_enabled.is_(True), Channel.sync_auto.is_(True))
    )
    channels = result.scalars().all()
    interval = max(get_effective_setting("sync_interval_seconds"), 60)
    enqueued = 0
    for ch in channels:
        due = (
            ch.last_sync_at is None or (now - (ch.last_sync_at or now)).total_seconds() >= interval
        )
        if not due:
            continue
        existing = await session.execute(
            select(SyncJob)
            .where(
                SyncJob.channel_id == ch.id,
                SyncJob.status.in_(["pending", "running"]),
            )
            .limit(1)
        )
        if existing.scalar_one_or_none() is not None:
            continue
        session.add(
            SyncJob(
                channel_id=ch.id,
                mode="auto",
                status="pending",
                requested_by="scheduler",
                max_attempts=5,
            )
        )
        enqueued += 1
    if enqueued:
        await session.commit()
    return enqueued


async def _maybe_enqueue_reconcile(session, now: datetime, state: dict) -> None:
    """Enqueue a periodic full reconcile if idle and due."""
    last = state.get("last_reconcile")
    if last is None or (now - last).total_seconds() >= RECONCILE_EVERY_SECONDS:
        existing = await session.execute(
            select(SyncJob)
            .where(SyncJob.mode == "reconcile", SyncJob.status.in_(["pending", "running"]))
            .limit(1)
        )
        if existing.scalar_one_or_none() is None:
            session.add(
                SyncJob(
                    mode="reconcile", status="pending", requested_by="scheduler", max_attempts=3
                )
            )
            await session.commit()
            state["last_reconcile"] = now


async def _run_job(job: SyncJob) -> None:
    async with SessionLocal() as session:
        # Re-read in this session
        job_id = job.id
        result = await session.get(SyncJob, job_id)
        if result is None:
            return
        job = result
        job_attempts = job.attempts or 0
        job_max_attempts = job.max_attempts or 1
        job_mode = job.mode

        now = datetime.now(timezone.utc)

        if job_mode not in ("media_backfill", "reconcile", "manual", "auto"):
            result.status = "failed"
            result.error = f"Unknown sync job mode: {job_mode}"
            result.finished_at = now
            await session.commit()
            logger.error("Sync job %s has unknown mode %r", job_id, job_mode)
            return

        try:
            if job.mode == "media_backfill":
                backfill_service = MediaBackfillService(session)
                recovered = await backfill_service.recover_stale_leases()
                if recovered:
                    logger.info("Recovered %s stale backfill lease(s)", recovered)
                processed = 0
                downloaded = 0
                failed = 0
                unavailable = 0
                retried = 0
                max_per_run = 25
                while processed < max_per_run:
                    job_claim = await backfill_service.claim_due_job()
                    if job_claim is None:
                        break
                    logger.info(
                        "Media backfill job claimed: id=%s channel_id=%s message_id=%s attempt=%s",
                        job_claim.id,
                        job_claim.channel_id,
                        job_claim.post_message_id,
                        job_claim.attempts,
                    )
                    final_state = await backfill_service.process_job(job_claim)
                    processed += 1
                    if final_state == "downloaded":
                        downloaded += 1
                    elif final_state == "failed":
                        failed += 1
                    elif final_state == "unavailable":
                        unavailable += 1
                    elif final_state == "retry_scheduled":
                        retried += 1
                logger.info(
                    "Media backfill batch complete: claimed=%s downloaded=%s failed=%s unavailable=%s retried=%s",
                    processed,
                    downloaded,
                    failed,
                    unavailable,
                    retried,
                )

                # Reschedule instead of marking done when more work remains.
                # This ensures pending/retryable jobs keep getting processed
                # across multiple SyncJob runs until the queue is drained.
                still_pending = await backfill_service.has_pending_jobs()
                if still_pending:
                    result.status = "pending"
                    result.error = None
                    result.finished_at = None
                    result.lease_until = None
                    result.lease_owner = None
                    result.run_after = now + timedelta(seconds=1)
                    logger.info(
                        "Media backfill SyncJob %s rescheduled: %s pending job(s) remain",
                        job.id,
                        processed,
                    )
                else:
                    result.status = "ok"
                    result.error = None
            elif job.mode == "reconcile":
                stats = await TelegramSyncService(session).reconcile_all(
                    limit_per_channel=get_effective_setting("sync_history_limit")
                )
                result.status = "ok"
                result.error = None
            else:
                if job.channel_id is None:
                    result.status = "failed"
                    result.error = f"Channel is required for mode '{job_mode}'"
                    result.finished_at = now
                    await session.commit()
                    return
                channel = await session.get(Channel, job.channel_id)
                if channel is None:
                    result.status = "failed"
                    result.error = "Channel not found"
                    result.finished_at = now
                    await session.commit()
                    return
                if getattr(channel, "source", None) == "web":
                    stats = await WebSyncService(session).sync_channel(channel)
                else:
                    stats = await TelegramSyncService(session).sync_channel(channel)
                # A sync error path may have rolled back the session, expiring
                # the SyncJob instance. Re-fetch it in async context before
                # updating its status.
                result = await session.get(SyncJob, job_id)
                if result is None:
                    return
                status = stats.get("status")
                if status == "ok":
                    result.status = "ok"
                    result.error = None
                elif status == "rate_limited":
                    # Defer the job until after the flood wait.
                    flood_until = stats.get("flood_wait_until")
                    result.status = "pending"
                    result.finished_at = None
                    result.lease_until = None
                    result.lease_owner = None
                    if flood_until:
                        result.run_after = flood_until
                    else:
                        result.run_after = now + timedelta(seconds=60)
                else:
                    # Permanent/error: retry with backoff or give up.
                    if job_attempts >= job_max_attempts:
                        result.status = "failed"
                    else:
                        result.status = "pending"
                        result.finished_at = None
                        result.lease_until = None
                        result.lease_owner = None
                        result.run_after = now + timedelta(seconds=_backoff_seconds(job_attempts))

            if result.status in ("ok", "failed"):
                result.finished_at = result.finished_at or now
            else:
                result.finished_at = None
            await session.commit()
            logger.info(
                "Sync job %s finished: mode=%s status=%s attempts=%s",
                job_id,
                job_mode,
                result.status,
                job_attempts,
            )
        except Exception as exc:
            logger.exception("Sync job %s failed: %s", job_id, exc)
            with contextlib.suppress(Exception):
                await session.rollback()
            result = await session.get(SyncJob, job_id)
            if result is None:
                return
            failed_at = datetime.now(timezone.utc)
            result.error = str(exc)[:1000]
            if job_attempts >= job_max_attempts:
                result.status = "failed"
                result.finished_at = failed_at
                result.lease_until = None
                result.lease_owner = None
            else:
                # Transient exception: honor retry policy with backoff.
                result.status = "pending"
                result.finished_at = None
                result.lease_until = None
                result.lease_owner = None
                result.run_after = failed_at + timedelta(seconds=_backoff_seconds(job_attempts))
            await session.commit()


async def worker_loop() -> None:
    setup_logging(level="INFO")
    logger.info(
        "TelegramFeed worker started; interval=%ss lease=%ss backfill_discovery_interval=%ss",
        settings.sync_interval_seconds,
        LEASE_SECONDS,
        BACKFILL_DISCOVERY_INTERVAL_SECONDS,
    )
    state = {"last_reconcile": None, "last_backfill_discovery": None}
    while True:
        try:
            async with SessionLocal() as session:
                # Pick up administrator-managed runtime settings once per loop.
                try:
                    await SettingService(session).refresh_runtime_settings()
                except Exception as exc:
                    logger.warning("Runtime settings refresh failed: %s", exc)
                # Recover stale leases after restarts / crashes (cheap, idempotent).
                recovered = await _recover_stale_leases(session)
                if recovered:
                    logger.info("Recovered %s stale lease(s)", recovered)

                backfill_service = MediaBackfillService(session)
                backfill_recovered = await backfill_service.recover_stale_leases()
                if backfill_recovered:
                    logger.info("Recovered %s stale media backfill lease(s)", backfill_recovered)

                now = datetime.now(timezone.utc)

                # Periodic, bounded discovery of historical posts missing media.
                # Only runs when no backfill job is already pending/processing so
                # we never enqueue duplicate work or scan the whole DB each cycle.
                last = state.get("last_backfill_discovery")
                due = True
                if last:
                    try:
                        due = (
                            now - datetime.fromisoformat(last)
                        ).total_seconds() >= BACKFILL_DISCOVERY_INTERVAL_SECONDS
                    except ValueError:
                        due = True
                if due and not await backfill_service.has_pending_jobs():
                    created = await backfill_service.auto_discover()
                    state["last_backfill_discovery"] = now.isoformat()
                    if created:
                        logger.info("Auto-discovered %d media backfill job(s)", created)
                        # Ensure the worker picks up the new jobs.
                        sync_service = SyncService(session)
                        existing = await session.execute(
                            select(SyncJob)
                            .where(
                                SyncJob.mode == "media_backfill",
                                SyncJob.status.in_(["pending", "running"]),
                            )
                            .limit(1)
                        )
                        if existing.scalar_one_or_none() is None:
                            await sync_service.request_sync(None, mode="media_backfill")

                # Ensure a media_backfill SyncJob exists whenever there are
                # pending/retryable backfill jobs but no SyncJob is queued or running.
                # This covers installations where discovery ran (e.g. API startup)
                # but no SyncJob was created, plus restarts where the previous
                # SyncJob finished without draining the queue.
                if await backfill_service.has_pending_jobs():
                    existing = await session.execute(
                        select(SyncJob)
                        .where(
                            SyncJob.mode == "media_backfill",
                            SyncJob.status.in_(["pending", "running"]),
                        )
                        .limit(1)
                    )
                    if existing.scalar_one_or_none() is None:
                        sync_service = SyncService(session)
                        await sync_service.request_sync(None, mode="media_backfill")
                        logger.info("Scheduled media_backfill SyncJob for pending job(s)")

                enqueued = await _enqueue_auto_sync(session, now)
                await _maybe_enqueue_reconcile(session, now, state)

                job = await _claim_due_job(session)
                if job is not None:
                    await _run_job(job)
                    continue
            if enqueued == 0:
                await asyncio.sleep(5)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Worker loop error")
            await asyncio.sleep(5)


if __name__ == "__main__":
    asyncio.run(worker_loop())
