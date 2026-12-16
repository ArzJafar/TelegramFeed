"""Category service."""

from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import Category
from app.models.channel import Channel


class CategoryService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_categories(self, user_id: Optional[int] = None):
        result = await self.session.execute(select(Category).order_by(Category.name.asc()))
        return result.scalars().all()

    async def get_category(self, category_id: int) -> Optional[Category]:
        result = await self.session.execute(select(Category).where(Category.id == category_id))
        return result.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> Optional[Category]:
        result = await self.session.execute(select(Category).where(Category.slug == slug))
        return result.scalar_one_or_none()

    async def create_category(
        self, name: str, slug: str, description: Optional[str], user_id: Optional[int]
    ) -> Category:
        category = Category(
            name=name,
            slug=slug,
            description=description,
            user_id=user_id,
        )
        self.session.add(category)
        await self.session.commit()
        await self.session.refresh(category)
        return category

    async def update_category(self, category_id: int, **fields) -> Optional[Category]:
        category = await self.get_category(category_id)
        if not category:
            return None
        for key, value in fields.items():
            if hasattr(category, key) and value is not None:
                setattr(category, key, value)
        await self.session.commit()
        await self.session.refresh(category)
        return category

    async def delete_category(self, category_id: int, default_category_id: int) -> bool:
        category = await self.get_category(category_id)
        if not category:
            return False
        # Reassign channels to default category before deleting
        await self.session.execute(
            update(Channel)
            .where(Channel.category_id == category_id)
            .values(category_id=default_category_id)
        )
        await self.session.delete(category)
        await self.session.commit()
        return True
