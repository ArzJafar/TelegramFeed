"""Telegram authentication service for the web Setup Wizard.

Manages the multi-step Telethon authorization flow:
1. API ID/Hash configuration
2. Phone number + code delivery
3. Code verification
4. Optional 2FA password verification

Intermediate auth state (phone, phone_code_hash) is held in memory keyed by
user id. This is MVP-grade: production should use a secure store.
"""

import logging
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

# In-memory auth state: user_id -> {phone, phone_code_hash, client}
_auth_state: dict[int, dict] = {}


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

    def is_authorized(self) -> bool:
        state = self._state()
        client = state.get("client")
        if client is None:
            return False
        try:
            return client.is_connected()  # best-effort
        except Exception:
            return False

    async def send_code(self, phone: str) -> None:
        """Request a login code from Telegram for the given phone number."""
        if not await self.is_configured():
            raise TelegramAuthError(
                "Telegram API_ID/API_HASH are not configured.", code="not_configured"
            )
        sess_path = self._session_file()
        api_id, api_hash = await self._resolve_credentials()
        client = TelegramClient(str(sess_path), api_id, api_hash)
        await client.connect()
        try:
            # If the session is already authorized, log out first so a fresh
            # auth flow can start (Telegram rejects send_code on an authorized
            # session with AuthRestartError).
            if await client.is_user_authorized():
                await client.log_out()
            result = await client.send_code_request(phone)
            self._state().update(
                {"phone": phone, "phone_code_hash": result.phone_code_hash, "client": client}
            )
        except PhoneNumberInvalidError as exc:
            await client.disconnect()
            raise TelegramAuthError(
                "Invalid phone number. Include country code, e.g. +989123456789.",
                code="invalid_phone",
            ) from exc
        except FloodWaitError as exc:
            await client.disconnect()
            raise TelegramAuthError(
                f"Telegram rate limit. Wait {exc.seconds}s and try again.", code="flood_wait"
            ) from exc
        except Exception as exc:
            await client.disconnect()
            raise TelegramAuthError(f"Failed to send code: {exc}", code="send_failed") from exc

    async def sign_in_with_code(self, code: str) -> None:
        """Verify the login code sent to the phone."""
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
            raise TelegramAuthError(
                f"Code verification failed: {exc}", code="verify_failed"
            ) from exc

    async def sign_in_with_password(self, password: str) -> None:
        """Complete sign-in with the 2FA password."""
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
        except Exception as exc:
            raise TelegramAuthError(
                f"Two-step verification failed: {exc}", code="password_failed"
            ) from exc

    async def ensure_authorized(self) -> bool:
        """Return True if a client is authorized and usable."""
        state = self._state()
        client = state.get("client")
        if client is None:
            return False
        if not state.get("authorized"):
            return False
        try:
            return await client.is_user_authorized()
        except Exception:
            return False

    def _session_file(self):
        from pathlib import Path

        p = Path(settings.session_path)
        p.mkdir(parents=True, exist_ok=True)
        return p / f"{settings.session_name}.session"

    async def disconnect(self) -> None:
        state = self._state()
        client = state.get("client")
        if client is not None:
            try:
                if client.is_connected():
                    await client.disconnect()
            except Exception:
                pass
            state["client"] = None
