"""Category service."""

from typing import Optional

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import Category
from app.models.channel import Channel


class CategoryService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_categories(self, user_id: Optional[int] = None):
        counts = (
            select(
                Channel.category_id.label("category_id"),
                func.count(Channel.id).label("channel_count"),
            )
            .where(Channel.category_id.is_not(None))
            .group_by(Channel.category_id)
            .subquery()
        )
        result = await self.session.execute(
            select(Category, func.coalesce(counts.c.channel_count, 0))
            .outerjoin(counts, counts.c.category_id == Category.id)
            .order_by(Category.name.asc())
        )
        categories = []
        for category, channel_count in result.all():
            # Transient attribute consumed by CategoryOut; not persisted.
            category.channel_count = int(channel_count or 0)
            categories.append(category)
        return categories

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
        category.channel_count = 0
        return category

    async def update_category(self, category_id: int, **fields) -> Optional[Category]:
        category = await self.get_category(category_id)
        if not category:
            return None
        # Only schema-allowed fields are applied; explicit nulls are honored
        # (e.g. description cleared) while schema validation rejects null
        # values for required fields (name/slug).
        for key, value in fields.items():
            if key in {"name", "slug", "description"}:
                setattr(category, key, value)
        await self.session.commit()
        await self.session.refresh(category)
        return category

    async def delete_category(self, category_id: int) -> bool:
        category = await self.get_category(category_id)
        if not category:
            return False
        # Detach channels rather than guessing a hardcoded default category id.
        await self.session.execute(
            update(Channel).where(Channel.category_id == category_id).values(category_id=None)
        )
        await self.session.delete(category)
        await self.session.commit()
        return True
