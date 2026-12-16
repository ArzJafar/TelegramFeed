"""Telegram client wrapper (Telethon)."""

import asyncio
import logging
from pathlib import Path
from typing import Optional

from telethon import TelegramClient

from app.core.config import get_settings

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

    async def get_client(self) -> TelegramClient:
        async with self._lock:
            if self._client is None:
                self._session_path.mkdir(parents=True, exist_ok=True)
                self._client = TelegramClient(
                    str(self._session_file),
                    settings.api_id,
                    settings.api_hash,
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

    @property
    def is_configured(self) -> bool:
        return bool(settings.api_id and settings.api_hash)

    def require_config(self, action: str) -> None:
        if not settings.api_id or not settings.api_hash:
            raise RuntimeError(
                f"Telegram API_ID/API_HASH not configured. Set them in .env before {action}."
            )


# Singleton manager
telegram_client = TelegramClientManager()
