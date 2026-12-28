"""Feed service."""

from datetime import datetime
from typing import Optional, Tuple

from sqlalchemy import func, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.query import resolve_sort_order
from app.models.bookmark import Bookmark
from app.models.category import Category
from app.models.channel import Channel
from app.models.media import Media
from app.models.post import Post
from app.models.post_media import PostMedia
from app.models.reading_state import ReadingState


class FeedService:
    def __init__(self, session: AsyncSession, user_id: int):
        self.session = session
        self.user_id = user_id

    async def get_feed(
        self,
        *,
        page: int,
        page_size: int,
        channel_id: Optional[int] = None,
        category_id: Optional[int] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        is_read: Optional[bool] = None,
        bookmarked: Optional[bool] = None,
        search: Optional[str] = None,
        sort: str = "-sent_at",
    ) -> Tuple[list, int]:
        query = select(Post).join(Channel, Channel.id == Post.channel_id)

        if channel_id is not None:
            query = query.where(Post.channel_id == channel_id)
        if category_id is not None:
            query = query.where(Channel.category_id == category_id)
        if start_date is not None:
            query = query.where(Post.sent_at >= start_date)
        if end_date is not None:
            query = query.where(Post.sent_at <= end_date)

        # Deleted posts excluded
        query = query.where(Post.deleted_at.is_(None))

        # Read/unread filter
        if is_read is not None:
            subq = select(ReadingState.channel_id, ReadingState.message_id).where(
                ReadingState.user_id == self.user_id,
                ReadingState.is_read.is_(True),
            )
            if is_read:
                query = query.where(tuple_(Post.channel_id, Post.message_id).in_(subq))
            else:
                query = query.where(tuple_(Post.channel_id, Post.message_id).not_in(subq))

        # Bookmarked filter
        if bookmarked is not None:
            subq = select(Bookmark.channel_id, Bookmark.message_id).where(
                Bookmark.user_id == self.user_id
            )
            if bookmarked:
                query = query.where(tuple_(Post.channel_id, Post.message_id).in_(subq))
            else:
                query = query.where(tuple_(Post.channel_id, Post.message_id).not_in(subq))

        # Search (simple ILIKE on content; wildcard characters are escaped)
        if search:
            escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            query = query.where(Post.content.ilike(f"%{escaped}%", escape="\\"))

        # Sorting (allowlisted columns only)
        query = query.order_by(resolve_sort_order(sort), Post.channel_id, Post.message_id)

        # Count
        count_query = select(func.count()).select_from(query.subquery())
        total = (await self.session.execute(count_query)).scalar_one()

        # Pagination
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size)

        result = await self.session.execute(query)
        posts = result.scalars().all()

        channel_ids = {p.channel_id for p in posts}
        post_keys = [(p.channel_id, p.message_id) for p in posts]
        channels = {}
        if channel_ids:
            channels_result = await self.session.execute(
                select(Channel).where(Channel.id.in_(channel_ids))
            )
            channels = {c.id: c for c in channels_result.scalars().all()}

        category_ids = {ch.category_id for ch in channels.values() if ch and ch.category_id}
        category_names = {}
        if category_ids:
            categories_result = await self.session.execute(
                select(Category).where(Category.id.in_(category_ids))
            )
            category_names = {c.id: c.name for c in categories_result.scalars().all()}

        # Only load relations for the exact posts on this page (not every post
        # in the channels shown) to avoid unbounded query amplification.
        media_file_ids = {p.media_file_id for p in posts if p.media_file_id}
        post_media_map: dict[tuple[int, int], list[int]] = {}
        if post_keys:
            pm_result = await self.session.execute(
                select(PostMedia)
                .where(tuple_(PostMedia.channel_id, PostMedia.message_id).in_(post_keys))
                .order_by(PostMedia.channel_id, PostMedia.message_id, PostMedia.position.asc())
            )
            for link in pm_result.scalars().all():
                post_media_map.setdefault((link.channel_id, link.message_id), []).append(
                    link.media_id
                )
        all_media_ids = set(media_file_ids)
        for ids in post_media_map.values():
            all_media_ids.update(ids)
        media_map = {}
        if all_media_ids:
            media_result = await self.session.execute(
                select(Media).where(Media.id.in_(all_media_ids))
            )
            media_map = {m.id: m for m in media_result.scalars().all()}

        read_map = {}
        if post_keys:
            read_result = await self.session.execute(
                select(
                    ReadingState.channel_id,
                    ReadingState.message_id,
                    ReadingState.is_read,
                ).where(
                    ReadingState.user_id == self.user_id,
                    tuple_(ReadingState.channel_id, ReadingState.message_id).in_(post_keys),
                )
            )
            read_map = {(r.channel_id, r.message_id): r.is_read for r in read_result.all()}

        bm_set = set()
        if post_keys:
            bm_result = await self.session.execute(
                select(Bookmark.channel_id, Bookmark.message_id).where(
                    Bookmark.user_id == self.user_id,
                    tuple_(Bookmark.channel_id, Bookmark.message_id).in_(post_keys),
                )
            )
            bm_set = {(b.channel_id, b.message_id) for b in bm_result.all()}

        items = []
        for p in posts:
            ch = channels.get(p.channel_id)

            def _to_dto(m):
                if m is None:
                    return None
                return {
                    "file_id": m.file_id,
                    "original_name": m.original_name,
                    "mime_type": m.mime_type,
                    "size_bytes": m.size_bytes or 0,
                    "width": m.width,
                    "height": m.height,
                    "duration_sec": m.duration_sec,
                }

            media = media_map.get(p.media_file_id) if p.media_file_id else None
            media_dto = _to_dto(media)
            ordered_media = [
                dto
                for mid in post_media_map.get((p.channel_id, p.message_id), [])
                if (dto := _to_dto(media_map.get(mid))) is not None
            ]
            if not ordered_media and media_dto is not None:
                ordered_media = [media_dto]
            if media_dto is None and ordered_media:
                media_dto = ordered_media[0]
            items.append(
                {
                    "channel_id": p.channel_id,
                    "message_id": p.message_id,
                    "grouped_id": p.grouped_id,
                    "sent_at": p.sent_at,
                    "content": p.content,
                    "content_preview": p.content[:200],
                    "media_type": p.media_type,
                    "media": media_dto,
                    "media_items": ordered_media,
                    "media_list": ordered_media,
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
                        "category_name": category_names.get(ch.category_id) if ch else None,
                        "source": ch.source if ch else None,
                    },
                }
            )

        pages = (total + page_size - 1) // page_size if page_size else 0
        return items, total, pages
