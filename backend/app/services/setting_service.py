"""Settings service."""

from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.setting import ApplicationSetting

# Documented default settings. Values are stored as strings.
DEFAULT_SETTINGS = {
    "app_name": ("TelegramFeed", "Application name"),
    "public_base_url": ("http://localhost:8000", "Public base URL of the API"),
    "app_base_path": ("/", "Base path for subpath deployments"),
    "trusted_embed_origins": ("", "Comma-separated origins allowed to embed the app"),
    "media_enabled": ("true", "Whether media download/serving is enabled"),
    "media_max_size_mb": ("50", "Max media file size in megabytes"),
    "sync_interval_seconds": ("300", "Automatic sync interval in seconds"),
    "sync_history_limit": ("200", "Max messages to sync per channel per run"),
}


class SettingService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_settings(self):
        result = await self.session.execute(
            select(ApplicationSetting).order_by(ApplicationSetting.key.asc())
        )
        return result.scalars().all()

    async def get(self, key: str) -> Optional[ApplicationSetting]:
        result = await self.session.execute(
            select(ApplicationSetting).where(ApplicationSetting.key == key)
        )
        return result.scalar_one_or_none()

    async def set(
        self, key: str, value: Optional[str], description: Optional[str] = None
    ) -> ApplicationSetting:
        setting = await self.get(key)
        if setting:
            setting.value = value
            if description is not None:
                setting.description = description
        else:
            setting = ApplicationSetting(key=key, value=value, description=description)
            self.session.add(setting)
        await self.session.commit()
        await self.session.refresh(setting)
        return setting

    async def seed_defaults(self) -> None:
        """Insert default settings for any keys not already present (idempotent)."""
        for key, (value, description) in DEFAULT_SETTINGS.items():
            existing = await self.get(key)
            if existing is None:
                self.session.add(ApplicationSetting(key=key, value=value, description=description))
        await self.session.commit()

    async def get_telegram_credentials(self) -> tuple[Optional[int], Optional[str]]:
        """Return (api_id, api_hash) stored in DB settings, or (None, None) if unset."""
        api_id_setting = await self.get("api_id")
        api_hash_setting = await self.get("api_hash")
        api_id: Optional[int] = None
        if api_id_setting and api_id_setting.value is not None:
            try:
                api_id = int(api_id_setting.value)
            except ValueError:
                api_id = None
        api_hash: Optional[str] = None
        if api_hash_setting and api_hash_setting.value is not None:
            api_hash = api_hash_setting.value
        return api_id, api_hash

    async def set_telegram_credentials(
        self, api_id: int, api_hash: str
    ) -> tuple[ApplicationSetting, ApplicationSetting]:
        """Atomically store both Telegram credentials in a single transaction."""
        api_id_setting = await self.get("api_id")
        if api_id_setting:
            api_id_setting.value = str(api_id)
        else:
            api_id_setting = ApplicationSetting(
                key="api_id", value=str(api_id), description="Telegram API ID (my.telegram.org)"
            )
            self.session.add(api_id_setting)
        api_hash_setting = await self.get("api_hash")
        if api_hash_setting:
            api_hash_setting.value = api_hash
        else:
            api_hash_setting = ApplicationSetting(
                key="api_hash",
                value=api_hash,
                description="Telegram API Hash (my.telegram.org)",
            )
            self.session.add(api_hash_setting)
        await self.session.commit()
        await self.session.refresh(api_id_setting)
        await self.session.refresh(api_hash_setting)
        return api_id_setting, api_hash_setting
