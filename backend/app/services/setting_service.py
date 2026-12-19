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
