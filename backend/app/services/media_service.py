"""Media service."""

from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.media import Media


class MediaService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_file_id(self, file_id: str) -> Optional[Media]:
        result = await self.session.execute(select(Media).where(Media.file_id == file_id))
        return result.scalar_one_or_none()

    async def create_media(self, **fields) -> Media:
        media = Media(**fields)
        self.session.add(media)
        await self.session.commit()
        await self.session.refresh(media)
        return media
