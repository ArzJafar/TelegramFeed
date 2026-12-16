"""Channel endpoints."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_admin
from app.core.db import get_db
from app.models.sync_state import SynchronizationState
from app.schemas.channel import ChannelCreate, ChannelOut, ChannelUpdate, SyncResult
from app.services.channel_service import ChannelService
from app.services.sync_service import SyncService
from app.telegram.client import telegram_client

router = APIRouter(prefix="/channels", tags=["channels"])


@router.get("", response_model=List[ChannelOut], tags=["channels"])
async def list_channels(
    session: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user),
):
    service = ChannelService(session)
    channels = await service.list_channels()
    return [ChannelOut.model_validate(c) for c in channels]


@router.post("", response_model=ChannelOut, status_code=status.HTTP_201_CREATED, tags=["channels"])
async def create_channel(
    payload: ChannelCreate,
    session: AsyncSession = Depends(get_db),
    current_user = Depends(require_admin),
):
    service = ChannelService(session)
    telegram_id = None
    title = payload.username
    url = None
    username = None
    if telegram_client.is_configured:
        try:
            client = await telegram_client.get_client()
            entity = await client.get_entity(payload.username)
            entity_id = getattr(entity, "id", None)
            if entity_id is not None and entity_id > 0:
                telegram_id = int(f"-100{entity_id}")
            title = getattr(entity, "title", payload.username)
            username = getattr(entity, "username", None)
            url = f"https://t.me/{username}" if username else None
        except Exception:
            pass
    else:
        raw = payload.username.strip()
        if raw.startswith("http"):
            raw = raw.split("/")[-1]
        username = raw.lstrip("@")
        url = f"https://t.me/{username}"

    if username and await service.get_by_username(username):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Channel already exists")

    channel = await service.create_channel(
        telegram_id=telegram_id or 0,
        title=title,
        username=username,
        url=url,
        category_id=payload.category_id,
        description=payload.description,
        sync_auto=payload.sync_auto,
        sync_history_limit=payload.sync_history_limit,
    )
    return ChannelOut.model_validate(channel)


@router.get("/{channel_id}", response_model=ChannelOut, tags=["channels"])
async def get_channel(
    channel_id: int,
    session: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user),
):
    service = ChannelService(session)
    channel = await service.get_channel(channel_id)
    if not channel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Channel not found")
    return ChannelOut.model_validate(channel)


@router.patch("/{channel_id}", response_model=ChannelOut, tags=["channels"])
async def update_channel(
    channel_id: int,
    payload: ChannelUpdate,
    session: AsyncSession = Depends(get_db),
    current_user = Depends(require_admin),
):
    service = ChannelService(session)
    fields = payload.model_dump(exclude_unset=True)
    channel = await service.update_channel(channel_id, **fields)
    if not channel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Channel not found")
    return ChannelOut.model_validate(channel)


@router.delete("/{channel_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["channels"])
async def delete_channel(
    channel_id: int,
    session: AsyncSession = Depends(get_db),
    current_user = Depends(require_admin),
):
    service = ChannelService(session)
    ok = await service.delete_channel(channel_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Channel not found")
    return


@router.post("/{channel_id}/sync", response_model=SyncResult, tags=["channels"])
async def sync_channel(
    channel_id: int,
    session: AsyncSession = Depends(get_db),
    current_user = Depends(require_admin),
):
    service = ChannelService(session)
    channel = await service.get_channel(channel_id)
    if not channel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Channel not found")
    if not channel.is_enabled:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Channel is disabled")
    # Enqueue a sync job; the worker performs the actual Telegram sync.
    sync_service = SyncService(session)
    await sync_service.request_sync(channel.id)
    return SyncResult(
        channel_id=channel.id,
        fetched=0,
        inserted=0,
        updated=0,
        last_message_id=None,
        status="queued",
    )


@router.get("/{channel_id}/sync-status", tags=["channels"])
async def sync_status(
    channel_id: int,
    session: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user),
):
    result = await session.execute(
        select(SynchronizationState).where(SynchronizationState.channel_id == channel_id)
    )
    state = result.scalar_one_or_none()
    if not state:
        return {"channel_id": channel_id, "status": "never_synced"}
    return {
        "channel_id": channel_id,
        "last_attempt_at": state.last_attempt_at,
        "last_success_at": state.last_success_at,
        "last_error": state.last_error,
        "error_count": state.error_count,
        "messages_fetched": state.messages_fetched,
        "messages_inserted": state.messages_inserted,
        "messages_updated": state.messages_updated,
        "flood_wait_until": state.flood_wait_until,
    }
