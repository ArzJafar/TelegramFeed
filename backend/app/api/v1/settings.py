"""Application settings endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.core.db import get_db
from app.schemas.settings import SettingOut, SettingUpdate
from app.services.audit_service import record_audit
from app.services.setting_service import (
    ALLOWED_SETTING_KEYS,
    SettingService,
)

router = APIRouter(prefix="/settings", tags=["settings"])

# Only runtime-applied settings are listed/editable. Secrets are managed by the
# dedicated Telegram setup endpoint and are never returned here.
ALLOWED_KEYS = ALLOWED_SETTING_KEYS


@router.get("", response_model=list[SettingOut], tags=["settings"])
async def list_settings(
    session: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    service = SettingService(session)
    # Ensure documented runtime keys are materialised (idempotent; normally
    # seeded at startup) so the admin UI always sees the effective defaults.
    await service.seed_defaults()
    settings = await service.list_settings()
    return [SettingOut.model_validate(s) for s in settings if s.key in ALLOWED_KEYS]


@router.patch("/{key}", response_model=SettingOut, tags=["settings"])
async def update_setting(
    key: str,
    payload: SettingUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    if key not in ALLOWED_KEYS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Setting '{key}' is not configurable",
        )
    service = SettingService(session)
    try:
        setting = await service.set(key, payload.value, payload.description)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from None
    await service.refresh_runtime_settings()
    ip = request.client.host if request.client is not None else None
    await record_audit(
        session,
        action="settings.update",
        user_id=current_user.id,
        target=key,
        meta={"value": setting.value},
        ip_address=ip,
    )
    return SettingOut.model_validate(setting)
