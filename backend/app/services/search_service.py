"""Search service."""

from datetime import datetime
from typing import Optional, Tuple

from sqlalchemy import desc, func, or_, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bookmark import Bookmark
from app.models.channel import Channel
from app.models.post import Post
from app.models.reading_state import ReadingState
from app.telegram.normalizer import normalize_query


class SearchService:
    def __init__(self, session: AsyncSession, user_id: int):
        self.session = session
        self.user_id = user_id

    async def search(
        self,
        *,
        q: str,
        channel_id: Optional[int] = None,
        category_id: Optional[int] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        is_read: Optional[bool] = None,
        page: int,
        page_size: int,
        sort: str = "-sent_at",
    ) -> Tuple[list, int, int]:
        norm_q = normalize_query(q)
        like_pattern = f"%{norm_q}%"

        query = (
            select(Post)
            .join(Channel, Channel.id == Post.channel_id)
            .where(Post.deleted_at.is_(None))
        )

        if channel_id is not None:
            query = query.where(Post.channel_id == channel_id)
        if category_id is not None:
            query = query.where(Channel.category_id == category_id)
        if start_date is not None:
            query = query.where(Post.sent_at >= start_date)
        if end_date is not None:
            query = query.where(Post.sent_at <= end_date)

        # Search on normalized content OR original content OR channel title
        query = query.where(
            or_(
                Post.content_norm.ilike(like_pattern),
                Post.content.ilike(like_pattern),
                Channel.title.ilike(like_pattern),
            )
        )

        if is_read is not None:
            subq = select(ReadingState.channel_id, ReadingState.message_id).where(
                ReadingState.user_id == self.user_id,
                ReadingState.is_read.is_(True),
            )
            if is_read:
                query = query.where(tuple_(Post.channel_id, Post.message_id).in_(subq))
            else:
                query = query.where(tuple_(Post.channel_id, Post.message_id).not_in(subq))

        order_col = desc(Post.sent_at) if sort == "-sent_at" else Post.sent_at
        query = query.order_by(order_col, Post.channel_id, Post.message_id)

        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.session.execute(count_query)).scalar_one()

        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size)

        result = await self.session.execute(query)
        posts = result.scalars().all()

        channel_ids = {p.channel_id for p in posts}
        channels_result = await self.session.execute(
            select(Channel).where(Channel.id.in_(channel_ids))
        )
        channels = {c.id: c for c in channels_result.scalars().all()}

        read_result = await self.session.execute(
            select(ReadingState.channel_id, ReadingState.message_id, ReadingState.is_read).where(
                ReadingState.user_id == self.user_id,
                ReadingState.channel_id.in_(channel_ids),
            )
        )
        read_map = {(r.channel_id, r.message_id): r.is_read for r in read_result.all()}

        bm_result = await self.session.execute(
            select(Bookmark.channel_id, Bookmark.message_id).where(Bookmark.user_id == self.user_id)
        )
        bm_set = {(b.channel_id, b.message_id) for b in bm_result.all()}

        items = []
        for p in posts:
            ch = channels.get(p.channel_id)
            items.append(
                {
                    "channel_id": p.channel_id,
                    "message_id": p.message_id,
                    "grouped_id": p.grouped_id,
                    "sent_at": p.sent_at,
                    "content": p.content,
                    "content_preview": p.content[:200],
                    "media_type": p.media_type,
                    "media": None,
                    "views": p.views,
                    "forwards": p.forwards,
                    "replies": p.replies,
                    "is_read": read_map.get((p.channel_id, p.message_id), False),
                    "is_bookmarked": (p.channel_id, p.message_id) in bm_set,
                    "tg_link": p.tg_link,
                    "channel": {
                        "id": ch.id if ch else p.channel_id,
                        "title": ch.title if ch else "",
                        "username": ch.username if ch else None,
                        "category_name": None,
                    },
                }
            )

        pages = (total + page_size - 1) // page_size if page_size else 0
        return items, total, pages
