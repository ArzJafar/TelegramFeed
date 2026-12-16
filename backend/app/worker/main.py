"""Background worker entrypoint.

Polls the sync_jobs table and performs Telegram synchronization for pending
jobs using Telethon. The API never runs Telethon directly.
"""

import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.models.channel import Channel
from app.models.sync_job import SyncJob
from app.telegram.sync import SyncService as TelegramSyncService

settings = get_settings()
logger = logging.getLogger("telegramfeed.worker")


async def _run_job(job: SyncJob) -> None:
    async with SessionLocal() as session:
        try:
            # Re-read in this session
            result = await session.get(SyncJob, job.id)
            if result is None:
                return
            result.status = "running"
            result.started_at = datetime.now(timezone.utc)
            await session.commit()

            sync_service = TelegramSyncService(session)
            if result.mode == "reconcile" or result.channel_id is None:
                # Reconcile all enabled channels
                stats = await sync_service.reconcile_all(limit_per_channel=settings.sync_history_limit)
                result.status = "ok"
                result.error = None
            else:
                channel = await session.get(Channel, result.channel_id)
                if channel is None:
                    result.status = "failed"
                    result.error = "Channel not found"
                    await session.commit()
                    return
                stats = await sync_service.sync_channel(channel)
                result.status = "ok" if stats.get("status") == "ok" else "failed"
                result.error = stats.get("error")

            result.finished_at = datetime.now(timezone.utc)
            await session.commit()
            logger.info(
                "Sync job %s finished: mode=%s status=%s",
                job.id,
                result.mode,
                result.status,
            )
        except Exception as exc:
            logger.exception("Sync job %s failed: %s", job.id, exc)
            result.status = "failed"
            result.error = str(exc)[:1000]
            result.finished_at = datetime.now(timezone.utc)
            await session.commit()


async def worker_loop() -> None:
    logger.info("TelegramFeed worker started; interval=%ss", settings.sync_interval_seconds)
    while True:
        try:
            async with SessionLocal() as session:
                result = await session.execute(
                    select(SyncJob)
                    .where(SyncJob.status == "pending")
                    .order_by(SyncJob.created_at.asc())
                    .limit(1)
                )
                job = result.scalars().first()
                if job is not None:
                    await _run_job(job)
                else:
                    await asyncio.sleep(5)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Worker loop error")
        # Respect interval but poll frequently enough for responsiveness
        await asyncio.sleep(5)
