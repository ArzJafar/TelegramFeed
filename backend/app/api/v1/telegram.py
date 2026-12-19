"""Telegram authentication API endpoints (web Setup Wizard).

Endpoints:
- GET    /api/v1/telegram/status   - connection + configuration status
- POST   /api/v1/telegram/setup    - save API ID / API Hash
- POST   /api/v1/telegram/connect/start - send login code to phone
- POST   /api/v1/telegram/connect/code  - verify login code
- POST   /api/v1/telegram/connect/password - verify 2FA password

Never returns API_HASH, session strings, or codes.
"""

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user, require_admin
from app.models.user import User
from app.schemas.base import BaseSchema
from app.services.telegram_service import TelegramAuthError, TelegramAuthService

router = APIRouter(prefix="/telegram", tags=["telegram"])


class TelegramStatusOut(BaseSchema):
    configured: bool
    authorized: bool
    needs_phone: bool
    needs_code: bool
    needs_password: bool


class TelegramSetupIn(BaseSchema):
    api_id: int
    api_hash: str


class TelegramConnectStartIn(BaseSchema):
    phone: str


class TelegramConnectCodeIn(BaseSchema):
    code: str


class TelegramConnectPasswordIn(BaseSchema):
    password: str


class TelegramResponse(BaseSchema):
    ok: bool
    detail: str | None = None


def _auth_service(user: User) -> TelegramAuthService:
    return TelegramAuthService(user_id=user.id)


@router.get("/status", response_model=TelegramStatusOut, tags=["telegram"])
async def telegram_status(
    current_user: User = Depends(get_current_user),
):
    svc = _auth_service(current_user)
    configured = svc.is_configured()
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
    current_user: User = Depends(require_admin),
):
    """Save Telegram API ID and API Hash to .env (requires restart to take effect in containers)."""
    from pathlib import Path

    env_path = Path(".env")
    if not env_path.exists():
        env_path = Path("backend/.env")
    if not env_path.exists():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=".env not found"
        )

    lines = env_path.read_text(encoding="utf-8").splitlines()
    out = []
    seen = set()
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("API_ID="):
            out.append(f"API_ID={payload.api_id}")
            seen.add("API_ID")
        elif stripped.startswith("API_HASH="):
            out.append(f"API_HASH={payload.api_hash}")
            seen.add("API_HASH")
        else:
            out.append(line)
    if "API_ID" not in seen:
        out.append(f"API_ID={payload.api_id}")
    if "API_HASH" not in seen:
        out.append(f"API_HASH={payload.api_hash}")
    env_path.write_text("\n".join(out) + "\n", encoding="utf-8")
    env_path.chmod(0o600)

    return TelegramResponse(
        ok=True,
        detail="API credentials saved. Restart containers to apply (./telegramfeed restart).",
    )


@router.post("/connect/start", response_model=TelegramResponse, tags=["telegram"])
async def telegram_connect_start(
    payload: TelegramConnectStartIn,
    current_user: User = Depends(get_current_user),
):
    """Send a login code to the user's phone number."""
    svc = _auth_service(current_user)
    if not svc.is_configured():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Telegram API_ID/API_HASH not configured",
        )
    try:
        await svc.send_code(payload.phone)
        return TelegramResponse(ok=True, detail="Code sent. Enter it in the next step.")
    except TelegramAuthError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message) from None


@router.post("/connect/code", response_model=TelegramResponse, tags=["telegram"])
async def telegram_connect_code(
    payload: TelegramConnectCodeIn,
    current_user: User = Depends(get_current_user),
):
    """Verify the login code. May require 2FA password next."""
    svc = _auth_service(current_user)
    try:
        await svc.sign_in_with_code(payload.code)
        if svc._state().get("needs_password"):
            return TelegramResponse(ok=True, detail="Two-step verification password required.")
        return TelegramResponse(ok=True, detail="Telegram connected successfully.")
    except TelegramAuthError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message) from None


@router.post("/connect/password", response_model=TelegramResponse, tags=["telegram"])
async def telegram_connect_password(
    payload: TelegramConnectPasswordIn,
    current_user: User = Depends(get_current_user),
):
    """Verify the 2FA password to complete sign-in."""
    svc = _auth_service(current_user)
    try:
        await svc.sign_in_with_password(payload.password)
        return TelegramResponse(ok=True, detail="Telegram connected successfully (2FA verified).")
    except TelegramAuthError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message) from None


@router.post("/disconnect", response_model=TelegramResponse, tags=["telegram"])
async def telegram_disconnect(
    current_user: User = Depends(get_current_user),
):
    """Clear the in-memory auth state (does not delete the session file)."""
    svc = _auth_service(current_user)
    await svc.disconnect()
    svc._state().clear()
    return TelegramResponse(ok=True, detail="Disconnected.")
