"""Application settings endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.core.db import get_db
from app.schemas.settings import SettingOut, SettingUpdate
from app.services.setting_service import SettingService

router = APIRouter(prefix="/settings", tags=["settings"])

# Secret keys are never returned by the list endpoint (handled via the dedicated
# Telegram setup endpoint instead).
_SECRET_KEYS = {"api_id", "api_hash"}

# Whitelist of configurable keys (example; MVP)
ALLOWED_KEYS = {
    "app_name",
    "public_base_url",
    "app_base_path",
    "trusted_embed_origins",
    "media_enabled",
    "media_max_size_mb",
    "sync_interval_seconds",
    "sync_history_limit",
}


@router.get("", response_model=list[SettingOut], tags=["settings"])
async def list_settings(
    session: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    service = SettingService(session)
    settings = await service.list_settings()
    return [SettingOut.model_validate(s) for s in settings if s.key not in _SECRET_KEYS]


@router.patch("/{key}", response_model=SettingOut, tags=["settings"])
async def update_setting(
    key: str,
    payload: SettingUpdate,
    session: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    if key not in ALLOWED_KEYS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Setting '{key}' is not configurable",
        )
    service = SettingService(session)
    setting = await service.set(key, payload.value, payload.description)
    return SettingOut.model_validate(setting)
