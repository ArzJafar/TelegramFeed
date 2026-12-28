"""Synchronization endpoints (worker-driven).

The API only enqueues sync jobs. The background worker performs the actual
Telegram synchronization and updates channel/sync-state records.
"""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_admin
from app.core.db import get_db
from app.models.channel import Channel
from app.schemas.channel import ChannelOut
from app.schemas.sync import ReconcileResponse, SyncStatusResponse
from app.services.sync_service import SyncService

router = APIRouter(prefix="/sync", tags=["sync"])


@router.post("/reconcile", response_model=ReconcileResponse, tags=["sync"])
async def reconcile(
    session: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    sync_service = SyncService(session)
    await sync_service.request_reconcile()
    return ReconcileResponse(status="queued", message="Reconciliation job queued")


@router.get("/status", response_model=SyncStatusResponse, tags=["sync"])
async def sync_status(
    session: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    result = await session.execute(select(Channel).order_by(Channel.title.asc()))
    channels = result.scalars().all()

    items = []
    for channel in channels:
        items.append(
            ChannelOut(
                id=channel.id,
                title=channel.title,
                username=channel.username,
                url=channel.url,
                category_id=channel.category_id,
                description=channel.description,
                is_enabled=channel.is_enabled,
                sync_auto=channel.sync_auto,
                sync_history_limit=channel.sync_history_limit,
                last_sync_at=channel.last_sync_at,
                last_sync_status=channel.last_sync_status,
                last_sync_error=channel.last_sync_error,
                synced_message_id=channel.synced_message_id,
                avatar_url=channel.avatar_url,
                source=channel.source or "mtproto",
            )
        )
    return SyncStatusResponse(channels=items)


@router.get("/jobs", tags=["sync"])
async def sync_jobs(
    limit: int = Query(50, ge=1, le=200),
    status_filter: Optional[str] = Query(None, pattern=r"^(pending|running|ok|failed)$"),
    session: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    sync_service = SyncService(session)
    jobs = await sync_service.get_jobs(limit=limit, status=status_filter)
    return [
        {
            "id": job.id,
            "channel_id": job.channel_id,
            "mode": job.mode,
            "status": job.status,
            "requested_by": job.requested_by,
            "error": job.error,
            "created_at": job.created_at,
            "started_at": job.started_at,
            "finished_at": job.finished_at,
        }
        for job in jobs
    ]
