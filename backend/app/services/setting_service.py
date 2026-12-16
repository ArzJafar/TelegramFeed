"""Settings service."""

from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.setting import ApplicationSetting


class SettingService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_settings(self):
        result = await self.session.execute(select(ApplicationSetting).order_by(ApplicationSetting.key.asc()))
        return result.scalars().all()

    async def get(self, key: str) -> Optional[ApplicationSetting]:
        result = await self.session.execute(select(ApplicationSetting).where(ApplicationSetting.key == key))
        return result.scalar_one_or_none()

    async def set(self, key: str, value: Optional[str], description: Optional[str] = None) -> ApplicationSetting:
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
