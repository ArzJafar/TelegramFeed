"""Telegram authentication service for the web Setup Wizard.

Manages the multi-step Telethon authorization flow:
1. API ID/Hash configuration
2. Phone number + code delivery
3. Code verification
4. Optional 2FA password verification

Intermediate auth state (phone, phone_code_hash) is held in memory keyed by
user id. This is MVP-grade: production should use a secure store.
"""

import asyncio
import logging
from pathlib import Path
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from telethon import TelegramClient
from telethon.errors import (
    FloodWaitError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    PhoneNumberInvalidError,
    SessionPasswordNeededError,
)

from app.core.config import get_settings
from app.services.setting_service import SettingService

settings = get_settings()
logger = logging.getLogger(__name__)

# In-memory auth state: user_id -> {phone, phone_code_hash, client, ...}
_auth_state: dict[int, dict] = {}
# The Telethon session file is a single shared resource; serialize login flows.
_FLOW_LOCK = asyncio.Lock()


class TelegramAuthError(Exception):
    def __init__(self, message: str, code: str = "telegram_error"):
        super().__init__(message)
        self.code = code
        self.message = message


class TelegramAuthService:
    def __init__(self, user_id: int, session: AsyncSession | None = None):
        self.user_id = user_id
        self.session = session

    async def _resolve_credentials(self) -> tuple[Optional[int], Optional[str]]:
        """Return (api_id, api_hash) from DB settings, falling back to environment."""
        if self.session is not None:
            service = SettingService(self.session)
            api_id, api_hash = await service.get_telegram_credentials()
            if api_id is not None or api_hash:
                return api_id, api_hash
        return settings.api_id, settings.api_hash

    async def is_configured(self) -> bool:
        api_id, api_hash = await self._resolve_credentials()
        return bool(api_id and api_hash)

    def _state(self) -> dict:
        return _auth_state.setdefault(self.user_id, {})

    async def is_authorized(self) -> bool:
        """Return True only if the client is connected and Telegram-authorised."""
        client = self._state().get("client")
        if client is None:
            return False
        try:
            if not client.is_connected():
                return False
            return bool(await client.is_user_authorized())
        except Exception:
            return False

    async def send_code(self, phone: str) -> None:
        """Request a login code from Telegram for the given phone number.

        An already-authorized session is never logged out implicitly; that would
        break the worker's shared Telegram session. The operator must explicitly
        revoke/reset the session file out of band before re-authenticating.
        """
        if not await self.is_configured():
            raise TelegramAuthError(
                "Telegram API_ID/API_HASH are not configured.", code="not_configured"
            )
        async with _FLOW_LOCK:
            await self._disconnect_client(self._state().get("client"))
            sess_path = self._session_file()
            api_id, api_hash = await self._resolve_credentials()
            client = TelegramClient(str(sess_path), api_id, api_hash)
            await client.connect()
            try:
                await self._reject_authorized_session(client)
                result = await client.send_code_request(phone)
                self._state().update(
                    {
                        "phone": phone,
                        "phone_code_hash": result.phone_code_hash,
                        "client": client,
                        "authorized": False,
                        "needs_password": False,
                    }
                )
            except PhoneNumberInvalidError as exc:
                await self._safe_disconnect(client)
                raise TelegramAuthError(
                    "Invalid phone number. Include country code, e.g. +989123456789.",
                    code="invalid_phone",
                ) from exc
            except FloodWaitError as exc:
                await self._safe_disconnect(client)
                raise TelegramAuthError(
                    f"Telegram rate limit. Wait {exc.seconds}s and try again.",
                    code="flood_wait",
                ) from exc
            except TelegramAuthError:
                raise
            except Exception as exc:
                await self._safe_disconnect(client)
                logger.warning("Telegram send_code failed: %s", exc.__class__.__name__)
                raise TelegramAuthError(
                    "Failed to send Telegram login code. Check server connectivity and credentials.",
                    code="send_failed",
                ) from exc

    async def sign_in_with_code(self, code: str) -> None:
        """Verify the login code sent to the phone."""
        async with _FLOW_LOCK:
            state = self._state()
            client = state.get("client")
            phone = state.get("phone")
            phone_code_hash = state.get("phone_code_hash")
            if client is None or not phone or not phone_code_hash:
                raise TelegramAuthError(
                    "No auth flow in progress. Start with phone number first.", code="no_flow"
                )
            try:
                await client.sign_in(phone=phone, code=code, phone_code_hash=phone_code_hash)
                state["authorized"] = True
                state["needs_password"] = False
                state.pop("phone_code_hash", None)
            except PhoneCodeInvalidError as exc:
                raise TelegramAuthError(
                    "Invalid code. Please check and try again.", code="invalid_code"
                ) from exc
            except PhoneCodeExpiredError as exc:
                raise TelegramAuthError(
                    "Code expired. Request a new one.", code="code_expired"
                ) from exc
            except SessionPasswordNeededError as exc:
                # 2FA is enabled; caller must provide the password next.
                state["needs_password"] = True
                raise TelegramAuthError(
                    "Two-step verification password required.", code="two_step_needed"
                ) from exc
            except Exception as exc:
                logger.warning("Telegram code verification failed: %s", exc.__class__.__name__)
                raise TelegramAuthError(
                    "Code verification failed. Check the code and try again.",
                    code="verify_failed",
                ) from exc

    async def sign_in_with_password(self, password: str) -> None:
        """Complete sign-in with the 2FA password."""
        async with _FLOW_LOCK:
            state = self._state()
            client = state.get("client")
            if client is None:
                raise TelegramAuthError("No auth flow in progress.", code="no_flow")
            if not state.get("needs_password"):
                raise TelegramAuthError(
                    "No two-step verification step pending.", code="no_password_step"
                )
            try:
                await client.sign_in(password=password)
                state["needs_password"] = False
                state["authorized"] = True
                state.pop("phone_code_hash", None)
            except Exception as exc:
                logger.warning("Telegram 2FA verification failed: %s", exc.__class__.__name__)
                raise TelegramAuthError(
                    "Two-step verification failed. Check the password and try again.",
                    code="password_failed",
                ) from exc

    async def _reject_authorized_session(self, client) -> None:
        if await client.is_user_authorized():
            await self._safe_disconnect(client)
            raise TelegramAuthError(
                "Telegram session is already authorized. Remove the existing "
                "session file before signing in with a different account.",
                code="already_authorized",
            )

    async def ensure_authorized(self) -> bool:
        """Return True if the managed client is authorized and usable."""
        if not await self.is_authorized():
            return False
        return bool(self._state().get("authorized"))

    def _session_file(self) -> Path:
        p = Path(settings.session_path)
        p.mkdir(parents=True, exist_ok=True)
        return p / f"{settings.session_name}.session"

    async def _safe_disconnect(self, client) -> None:
        if client is None:
            return
        try:
            if client.is_connected():
                await client.disconnect()
        except Exception:
            pass

    async def _disconnect_client(self, client) -> None:
        await self._safe_disconnect(client)

    async def disconnect(self) -> None:
        state = self._state()
        await self._disconnect_client(state.get("client"))
        state["client"] = None
        state["authorized"] = False
