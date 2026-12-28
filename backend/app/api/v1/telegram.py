"""Telegram authentication API endpoints (web Setup Wizard).

Endpoints:
- GET    /api/v1/telegram/status   - connection + configuration status
- POST   /api/v1/telegram/setup    - save API ID / API Hash
- POST   /api/v1/telegram/connect/start - send login code to phone
- POST   /api/v1/telegram/connect/code  - verify login code
- POST   /api/v1/telegram/connect/password - verify 2FA password

Never returns API_HASH, session strings, or codes.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_admin
from app.core.db import get_db
from app.core.rate_limit import enforce_auth_rate_limit
from app.models.user import User
from app.schemas.base import BaseSchema
from app.services.audit_service import record_audit
from app.services.setting_service import SettingService
from app.services.telegram_service import TelegramAuthError, TelegramAuthService

router = APIRouter(prefix="/telegram", tags=["telegram"])


class TelegramStatusOut(BaseSchema):
    configured: bool
    authorized: bool
    needs_phone: bool
    needs_code: bool
    needs_password: bool


class TelegramSetupIn(BaseSchema):
    api_id: int = Field(gt=0)
    api_hash: str = Field(min_length=8, max_length=255)


class TelegramConnectStartIn(BaseSchema):
    phone: str = Field(min_length=5, max_length=32)


class TelegramConnectCodeIn(BaseSchema):
    code: str = Field(min_length=1, max_length=32)


class TelegramConnectPasswordIn(BaseSchema):
    password: str = Field(min_length=1, max_length=255)


class TelegramResponse(BaseSchema):
    ok: bool
    detail: str | None = None


def _auth_service(user_id: int, session: AsyncSession) -> TelegramAuthService:
    return TelegramAuthService(user_id, session)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client is not None else "unknown"


@router.get("/status", response_model=TelegramStatusOut, tags=["telegram"])
async def telegram_status(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    svc = _auth_service(current_user.id, session)
    configured = await svc.is_configured()
    state = svc._state()
    authorized = bool(state.get("authorized"))
    needs_phone = configured and not authorized and not state.get("phone")
    needs_code = (
        configured
        and bool(state.get("phone"))
        and not authorized
        and not state.get("needs_password")
    )
    needs_password = configured and bool(state.get("needs_password")) and not authorized
    return TelegramStatusOut(
        configured=configured,
        authorized=authorized,
        needs_phone=needs_phone,
        needs_code=needs_code,
        needs_password=needs_password,
    )


@router.post(
    "/setup", response_model=TelegramResponse, status_code=status.HTTP_200_OK, tags=["telegram"]
)
async def telegram_setup(
    payload: TelegramSetupIn,
    request: Request,
    current_user: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
):
    """Save Telegram API ID and API Hash to application settings (requires restart to take effect in containers)."""
    enforce_auth_rate_limit(f"telegram-setup:{current_user.id}:{_client_ip(request)}")
    service = SettingService(session)
    await service.set_telegram_credentials(payload.api_id, payload.api_hash)
    await record_audit(
        session,
        action="telegram.setup",
        user_id=current_user.id,
        target="credentials",
        ip_address=_client_ip(request),
    )

    return TelegramResponse(
        ok=True,
        detail="Telegram API credentials saved. Restart containers to apply (./telegramfeed restart).",
    )


@router.post("/connect/start", response_model=TelegramResponse, tags=["telegram"])
async def telegram_connect_start(
    payload: TelegramConnectStartIn,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    """Send a login code to the user's phone number."""
    enforce_auth_rate_limit(f"telegram-start:{current_user.id}:{_client_ip(request)}")
    svc = _auth_service(current_user.id, session)
    if not await svc.is_configured():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Telegram API_ID/API_HASH not configured",
        )
    try:
        await svc.send_code(payload.phone)
        await record_audit(
            session,
            action="telegram.connect_start",
            user_id=current_user.id,
            ip_address=_client_ip(request),
        )
        return TelegramResponse(ok=True, detail="Code sent. Enter it in the next step.")
    except TelegramAuthError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message) from None


@router.post("/connect/code", response_model=TelegramResponse, tags=["telegram"])
async def telegram_connect_code(
    payload: TelegramConnectCodeIn,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    """Verify the login code. May require 2FA password next."""
    enforce_auth_rate_limit(f"telegram-code:{current_user.id}:{_client_ip(request)}")
    svc = _auth_service(current_user.id, session)
    try:
        await svc.sign_in_with_code(payload.code)
        await record_audit(
            session,
            action="telegram.connect_code",
            user_id=current_user.id,
            meta={"needs_password": bool(svc._state().get("needs_password"))},
            ip_address=_client_ip(request),
        )
        if svc._state().get("needs_password"):
            return TelegramResponse(ok=True, detail="Two-step verification password required.")
        return TelegramResponse(ok=True, detail="Telegram connected successfully.")
    except TelegramAuthError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message) from None


@router.post("/connect/password", response_model=TelegramResponse, tags=["telegram"])
async def telegram_connect_password(
    payload: TelegramConnectPasswordIn,
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    """Verify the 2FA password to complete sign-in."""
    enforce_auth_rate_limit(f"telegram-password:{current_user.id}:{_client_ip(request)}")
    svc = _auth_service(current_user.id, session)
    try:
        await svc.sign_in_with_password(payload.password)
        await record_audit(
            session,
            action="telegram.connect_password",
            user_id=current_user.id,
            ip_address=_client_ip(request),
        )
        return TelegramResponse(ok=True, detail="Telegram connected successfully (2FA verified).")
    except TelegramAuthError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message) from None


@router.post("/disconnect", response_model=TelegramResponse, tags=["telegram"])
async def telegram_disconnect(
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    """Clear the in-memory auth state (does not delete the session file)."""
    svc = _auth_service(current_user.id, session)
    await svc.disconnect()
    svc._state().clear()
    await record_audit(
        session,
        action="telegram.disconnect",
        user_id=current_user.id,
        ip_address=_client_ip(request),
    )
    return TelegramResponse(ok=True, detail="Disconnected.")
