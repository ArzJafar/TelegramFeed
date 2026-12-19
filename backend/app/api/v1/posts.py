"""Post endpoints: read/unread and bookmarks."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.db import get_db
from app.models.bookmark import Bookmark
from app.models.post import Post
from app.models.reading_state import ReadingState
from app.schemas.post import BookmarkRequest, PostKey, ReadUpdateRequest

router = APIRouter(prefix="/posts", tags=["posts"])


def _dialect_insert(session: AsyncSession):
    """Return the dialect-specific insert construct supporting ON CONFLICT.

    PostgreSQL and SQLite both support upsert via their dialect insert types;
    the generic sqlalchemy.insert does not expose on_conflict_* on this SQLAlchemy
    version, so we dispatch on the bound dialect.
    """
    dialect = session.bind.dialect.name
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert as upsert_insert
    else:
        from sqlalchemy.dialects.sqlite import insert as upsert_insert
    return upsert_insert


async def _assert_posts_exist(session: AsyncSession, keys: list[PostKey]) -> None:
    """Verify every (channel_id, message_id) pair exists as a composite.

    Uses an OR of AND pairs so a post with channel A/message B cannot be
    falsely matched by two different posts sharing one component each.
    Dialect-safe (works on SQLite and PostgreSQL).
    """
    if not keys:
        return
    conditions = [
        (Post.channel_id == k.channel_id) & (Post.message_id == k.message_id) for k in keys
    ]
    result = await session.execute(select(Post).where(or_(*conditions)))
    found = {(r.channel_id, r.message_id) for r in result.scalars().all()}
    missing = [k for k in keys if (k.channel_id, k.message_id) not in found]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Some posts not found",
        )


@router.patch("/read", tags=["posts"])
async def update_read(
    payload: ReadUpdateRequest,
    session: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Mark a batch of posts as read/unread (idempotent)."""
    keys = [(k.channel_id, k.message_id) for k in payload.posts]
    if not keys:
        return {"updated": 0}
    await _assert_posts_exist(session, payload.posts)
    insert = _dialect_insert(session)
    rows = [
        {
            "user_id": current_user.id,
            "channel_id": channel_id,
            "message_id": message_id,
            "is_read": payload.is_read,
        }
        for channel_id, message_id in keys
    ]
    stmt = (
        insert(ReadingState)
        .values(rows)
        .on_conflict_do_update(
            index_elements=["user_id", "channel_id", "message_id"],
            set_={"is_read": insert(ReadingState).excluded.is_read},
        )
    )
    await session.execute(stmt)
    await session.commit()
    return {"updated": len(rows)}


@router.post("/bookmark", response_model=dict, status_code=status.HTTP_201_CREATED, tags=["posts"])
async def bookmark_post(
    payload: BookmarkRequest,
    session: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Bookmark a post (idempotent)."""
    await _assert_posts_exist(session, [payload])
    insert = _dialect_insert(session)
    stmt = (
        insert(Bookmark)
        .values(
            user_id=current_user.id,
            channel_id=payload.channel_id,
            message_id=payload.message_id,
        )
        .on_conflict_do_nothing(index_elements=["user_id", "channel_id", "message_id"])
    )
    await session.execute(stmt)
    await session.commit()
    return {"bookmarked": True}


@router.delete("/bookmark", response_model=dict, tags=["posts"])
async def unbookmark_post(
    payload: BookmarkRequest,
    session: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Remove a bookmark (idempotent)."""
    await session.execute(
        delete(Bookmark).where(
            Bookmark.user_id == current_user.id,
            Bookmark.channel_id == payload.channel_id,
            Bookmark.message_id == payload.message_id,
        )
    )
    await session.commit()
    return {"bookmarked": False}
