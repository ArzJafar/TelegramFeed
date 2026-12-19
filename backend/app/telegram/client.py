"""Telegram client wrapper (Telethon)."""

import asyncio
import logging
from pathlib import Path
from typing import Optional

from telethon import TelegramClient

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.services.setting_service import SettingService

settings = get_settings()
logger = logging.getLogger(__name__)


class TelegramClientManager:
    """Manages a single Telethon client instance with session persistence.

    Only one process (the worker) should hold the Telegram connection at a time.
    """

    def __init__(self):
        self._client: Optional[TelegramClient] = None
        self._lock = asyncio.Lock()
        self._session_path = Path(settings.session_path)
        self._session_file = self._session_path / f"{settings.session_name}.session"

    async def _resolve_credentials(self) -> tuple[Optional[int], Optional[str]]:
        """Return (api_id, api_hash) from DB settings, falling back to environment."""
        async with SessionLocal() as session:
            service = SettingService(session)
            api_id, api_hash = await service.get_telegram_credentials()
        resolved_id: Optional[int] = api_id if api_id is not None else settings.api_id
        resolved_hash: Optional[str] = api_hash if api_hash is not None else settings.api_hash
        return resolved_id, resolved_hash

    async def get_client(self) -> TelegramClient:
        async with self._lock:
            if self._client is None:
                self._session_path.mkdir(parents=True, exist_ok=True)
                api_id, api_hash = await self._resolve_credentials()
                self._client = TelegramClient(
                    str(self._session_file),
                    api_id,
                    api_hash,
                )
                await self._client.connect()
                if not await self._client.is_user_authorized():
                    raise RuntimeError(
                        "Telegram session not authenticated. Run interactive login first (phone code + optional 2FA)."
                    )
            if not self._client.is_connected():
                await self._client.connect()
            return self._client

    async def disconnect(self) -> None:
        async with self._lock:
            if self._client is not None:
                try:
                    if self._client.is_connected():
                        await self._client.disconnect()
                finally:
                    self._client = None

    async def is_authorized(self) -> bool:
        try:
            client = await self.get_client()
            return await client.is_user_authorized()
        except Exception:
            return False

    @property
    def session_file(self) -> Path:
        return self._session_file

    async def require_config(self, action: str) -> None:
        api_id, api_hash = await self._resolve_credentials()
        if not api_id or not api_hash:
            raise RuntimeError(
                f"Telegram API_ID/API_HASH not configured. Set them before {action}."
            )


# Singleton manager
telegram_client = TelegramClientManager()
