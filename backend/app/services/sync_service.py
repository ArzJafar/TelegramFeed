"""Sync service (API side).

The API enqueues sync jobs; the background worker performs the actual
Telegram synchronization. This keeps the API decoupled from Telethon.
"""

from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sync_job import SyncJob


class SyncService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def request_sync(self, channel_id: int, mode: str = "manual") -> SyncJob:
        """Create a pending sync job for a channel."""
        job = SyncJob(
            channel_id=channel_id,
            mode=mode,
            status="pending",
            requested_by="admin",
        )
        self.session.add(job)
        await self.session.commit()
        await self.session.refresh(job)
        return job

    async def request_reconcile(self) -> SyncJob:
        """Create a pending full-reconcile job."""
        job = SyncJob(
            channel_id=None,
            mode="reconcile",
            status="pending",
            requested_by="admin",
        )
        self.session.add(job)
        await self.session.commit()
        await self.session.refresh(job)
        return job

    async def get_recent_jobs(self, limit: int = 50):
        result = await self.session.execute(
            select(SyncJob).order_by(SyncJob.created_at.desc()).limit(limit)
        )
        return result.scalars().all()

    async def get_jobs(self, limit: int = 50, status: Optional[str] = None):
        query = select(SyncJob).order_by(SyncJob.created_at.desc()).limit(limit)
        if status is not None:
            query = query.where(SyncJob.status == status)
        result = await self.session.execute(query)
        return result.scalars().all()
