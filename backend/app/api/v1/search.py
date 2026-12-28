"""Search endpoints."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.db import get_db
from app.core.query import SORT_QUERY_PATTERN
from app.schemas.search import SearchResponse
from app.services.search_service import SearchService

router = APIRouter(prefix="/search", tags=["search"])


@router.get("", response_model=SearchResponse, tags=["search"])
async def search_posts(
    q: str = Query(..., min_length=1, max_length=500),
    channel_id: Optional[int] = Query(None),
    category_id: Optional[int] = Query(None),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    is_read: Optional[bool] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    sort: str = Query("-sent_at", pattern=SORT_QUERY_PATTERN),
    session: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    service = SearchService(session, user_id=current_user.id)
    items, total, pages = await service.search(
        q=q,
        channel_id=channel_id,
        category_id=category_id,
        start_date=start_date,
        end_date=end_date,
        is_read=is_read,
        page=page,
        page_size=page_size,
        sort=sort,
    )
    return SearchResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )
