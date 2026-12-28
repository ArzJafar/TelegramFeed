"""Channel service."""

from typing import Optional

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import Category
from app.models.channel import Channel
from app.models.media import Media
from app.models.media_backfill_job import MediaBackfillJob
from app.models.sync_job import SyncJob

_UNSET = object()
_UPDATABLE_FIELDS = {
    "title",
    "category_id",
    "description",
    "is_enabled",
    "sync_auto",
    "sync_history_limit",
}


class ChannelService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_channels(self, user_id: Optional[int] = None):
        result = await self.session.execute(select(Channel).order_by(Channel.title.asc()))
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
        source: str = "web",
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
            source=source,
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
            if key in _UPDATABLE_FIELDS:
                # Explicit nulls are honored for nullable fields (category_id,
                # description); schemas reject nulls for required columns.
                setattr(channel, key, value)
        await self.session.commit()
        await self.session.refresh(channel)
        return channel

    async def delete_channel(self, channel_id: int) -> bool:
        channel = await self.get_channel(channel_id)
        if not channel:
            return False
        # Keep historical media metadata/files and sync-job history, but
        # detach them from the deleted channel (DB FKs are SET NULL); remove
        # backfill jobs (DB FK CASCADE). Perform these explicitly so behavior
        # is identical on SQLite tests where FK enforcement may be disabled.
        await self.session.execute(
            update(Media).where(Media.channel_id == channel_id).values(channel_id=None)
        )
        await self.session.execute(
            update(SyncJob).where(SyncJob.channel_id == channel_id).values(channel_id=None)
        )
        await self.session.execute(
            delete(MediaBackfillJob).where(MediaBackfillJob.channel_id == channel_id)
        )
        await self.session.delete(channel)
        await self.session.commit()
        return True

    async def set_sync_state(
        self,
        channel_id: int,
        *,
        last_sync_at=_UNSET,
        last_sync_status=_UNSET,
        last_sync_error=_UNSET,
        synced_message_id=_UNSET,
    ) -> None:
        values = {}
        if last_sync_at is not _UNSET:
            values["last_sync_at"] = last_sync_at
        if last_sync_status is not _UNSET:
            values["last_sync_status"] = last_sync_status
        if last_sync_error is not _UNSET:
            values["last_sync_error"] = last_sync_error
        if synced_message_id is not _UNSET:
            values["synced_message_id"] = synced_message_id
        if not values:
            return
        await self.session.execute(update(Channel).where(Channel.id == channel_id).values(**values))
        await self.session.commit()

    async def category_exists(self, category_id: int) -> bool:
        result = await self.session.execute(select(Category.id).where(Category.id == category_id))
        return result.scalar_one_or_none() is not None

    async def ensure_category(self, category_id: Optional[int]) -> Optional[int]:
        if category_id is None:
            return None
        return category_id if await self.category_exists(category_id) else None
