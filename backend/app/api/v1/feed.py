"""Feed endpoints."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.db import get_db
from app.core.query import SORT_QUERY_PATTERN
from app.schemas.feed import FeedResponse
from app.services.feed_service import FeedService

router = APIRouter(prefix="/feed", tags=["feed"])


@router.get("", response_model=FeedResponse, tags=["feed"])
async def get_feed(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    channel_id: Optional[int] = Query(None),
    category_id: Optional[int] = Query(None),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    is_read: Optional[bool] = Query(None),
    bookmarked: Optional[bool] = Query(None),
    search: Optional[str] = Query(None, max_length=500),
    sort: str = Query("-sent_at", pattern=SORT_QUERY_PATTERN),
    session: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    service = FeedService(session, user_id=current_user.id)
    items, total, pages = await service.get_feed(
        page=page,
        page_size=page_size,
        channel_id=channel_id,
        category_id=category_id,
        start_date=start_date,
        end_date=end_date,
        is_read=is_read,
        bookmarked=bookmarked,
        search=search,
        sort=sort,
    )
    return FeedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )
