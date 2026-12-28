"""Channel endpoints."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_admin
from app.core.db import get_db
from app.models.sync_state import SynchronizationState
from app.schemas.channel import ChannelCreate, ChannelOut, ChannelUpdate, SyncResult
from app.services.audit_service import record_audit
from app.services.channel_service import ChannelService
from app.services.sync_service import SyncService
from app.tgfeed.client import normalize_username
from app.tgfeed.parser import TgfeedError

router = APIRouter(prefix="/channels", tags=["channels"])


def _is_private_link(raw: str) -> bool:
    value = raw.strip().lower()
    if value.startswith("+") or value.startswith("joinchat/"):
        return True
    if value.startswith("tg://join") or value.startswith("tg://resolve"):
        # tg://resolve is only public when a domain is supplied; treat bare forms as private.
        if value.startswith("tg://join"):
            return True
        return "domain=" not in value
    markers = (
        "t.me/+",
        "telegram.me/+",
        "t.me/joinchat",
        "telegram.me/joinchat",
        "t.me/c/",
        "telegram.me/c/",
        "/joinchat/",
        "/+",
    )
    return any(marker in value for marker in markers)


@router.get("", response_model=List[ChannelOut], tags=["channels"])
async def list_channels(
    session: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    service = ChannelService(session)
    channels = await service.list_channels()
    return [ChannelOut.model_validate(c) for c in channels]


@router.post("", response_model=ChannelOut, status_code=status.HTTP_201_CREATED, tags=["channels"])
async def create_channel(
    payload: ChannelCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    """Create a pending channel and enqueue a sync job.

    The API never opens the Telegram session. The worker resolves the entity
    (telegram_id/title) and performs the actual sync. Returns 201 with pending
    state; the client polls /{id}/sync-status until resolved.
    """
    service = ChannelService(session)
    if payload.category_id is not None and not await service.category_exists(payload.category_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Category not found")

    raw = payload.username.strip()
    if _is_private_link(raw):
        # Private/invite links are not readable via the public web preview.
        # Preserve the existing MTProto/Telethon path for them.
        candidate = raw
        if candidate.startswith("http"):
            candidate = candidate.split("/")[-1]
        username = candidate.lstrip("@").rstrip("/")
        if not username:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid channel username"
            )
        source = "mtproto"
        url = raw if raw.startswith("http") else f"https://t.me/{username}"
    else:
        try:
            username = normalize_username(raw)
        except TgfeedError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from None
        source = "web"
        url = f"https://t.me/{username}"

    if await service.get_by_username(username):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Channel already exists")

    # Pending channel: surrogate id assigned on insert, metadata filled by the worker.
    channel = await service.create_channel(
        telegram_id=None,
        title=username,
        username=username,
        url=url,
        category_id=payload.category_id,
        description=payload.description,
        sync_auto=payload.sync_auto,
        sync_history_limit=payload.sync_history_limit,
        source=source,
    )
    # Enqueue a sync job; the worker resolves metadata and syncs.
    sync_service = SyncService(session)
    await sync_service.request_sync(channel.id, mode="manual")
    await record_audit(
        session,
        action="channel.create",
        user_id=current_user.id,
        target=str(channel.id),
        meta={"username": username, "source": source, "category_id": payload.category_id},
        ip_address=request.client.host if request.client is not None else None,
    )
    return ChannelOut.model_validate(channel)


@router.get("/{channel_id}", response_model=ChannelOut, tags=["channels"])
async def get_channel(
    channel_id: int,
    session: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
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
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    service = ChannelService(session)
    fields = payload.model_dump(exclude_unset=True)
    if (
        "category_id" in fields
        and fields["category_id"] is not None
        and not await service.category_exists(fields["category_id"])
    ):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Category not found")
    channel = await service.update_channel(channel_id, **fields)
    if not channel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Channel not found")
    await record_audit(
        session,
        action="channel.update",
        user_id=current_user.id,
        target=str(channel_id),
        meta={"fields": sorted(fields.keys())},
        ip_address=request.client.host if request.client is not None else None,
    )
    return ChannelOut.model_validate(channel)


@router.delete("/{channel_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["channels"])
async def delete_channel(
    channel_id: int,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    service = ChannelService(session)
    ok = await service.delete_channel(channel_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Channel not found")
    await record_audit(
        session,
        action="channel.delete",
        user_id=current_user.id,
        target=str(channel_id),
        ip_address=request.client.host if request.client is not None else None,
    )
    return


@router.post("/{channel_id}/sync", response_model=SyncResult, tags=["channels"])
async def sync_channel(
    channel_id: int,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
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
    await record_audit(
        session,
        action="channel.sync",
        user_id=current_user.id,
        target=str(channel.id),
        meta={"mode": "manual"},
        ip_address=request.client.host if request.client is not None else None,
    )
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
    current_user=Depends(get_current_user),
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
