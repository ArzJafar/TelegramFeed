"""Channel service."""

from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import Category
from app.models.channel import Channel


class ChannelService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_channels(self, user_id: Optional[int] = None):
        result = await self.session.execute(
            select(Channel).order_by(Channel.title.asc())
        )
        return result.scalars().all()

    async def get_channel(self, channel_id: int) -> Optional[Channel]:
        result = await self.session.execute(select(Channel).where(Channel.id == channel_id))
        return result.scalar_one_or_none()

    async def get_by_username(self, username: str) -> Optional[Channel]:
        result = await self.session.execute(select(Channel).where(Channel.username == username))
        return result.scalar_one_or_none()

    async def create_channel(
        self,
        telegram_id: Optional[int],
        title: str,
        username: Optional[str],
        url: Optional[str],
        category_id: Optional[int],
        description: Optional[str],
        sync_auto: bool,
        sync_history_limit: int,
    ) -> Channel:
        channel = Channel(
            telegram_id=telegram_id,
            title=title,
            username=username,
            url=url,
            category_id=category_id,
            description=description,
            sync_auto=sync_auto,
            sync_history_limit=sync_history_limit,
        )
        self.session.add(channel)
        await self.session.commit()
        await self.session.refresh(channel)
        return channel

    async def update_channel(self, channel_id: int, **fields) -> Optional[Channel]:
        channel = await self.get_channel(channel_id)
        if not channel:
            return None
        for key, value in fields.items():
            if hasattr(channel, key) and value is not None:
                setattr(channel, key, value)
        await self.session.commit()
        await self.session.refresh(channel)
        return channel

    async def delete_channel(self, channel_id: int) -> bool:
        channel = await self.get_channel(channel_id)
        if not channel:
            return False
        await self.session.delete(channel)
        await self.session.commit()
        return True

    async def set_sync_state(
        self,
        channel_id: int,
        *,
        last_sync_at=None,
        last_sync_status: Optional[str] = None,
        last_sync_error: Optional[str] = None,
        synced_message_id: Optional[int] = None,
    ) -> None:
        await self.session.execute(
            update(Channel)
            .where(Channel.id == channel_id)
            .values(
                last_sync_at=last_sync_at,
                last_sync_status=last_sync_status,
                last_sync_error=last_sync_error,
                synced_message_id=synced_message_id,
            )
        )
        await self.session.commit()

    async def ensure_category(self, category_id: Optional[int]) -> Optional[int]:
        if category_id is None:
            return None
        result = await self.session.execute(select(Category).where(Category.id == category_id))
        return category_id if result.scalar_one_or_none() else None
