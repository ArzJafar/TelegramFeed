"""Health endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.schemas.health import HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["health"])
async def health():
    """Liveness probe: confirms the API process is running."""
    return HealthResponse(status="ok", service="telegramfeed-api")


@router.get("/health/ready", response_model=HealthResponse, tags=["health"])
async def health_ready(
    session: AsyncSession = Depends(get_db),
):
    """Readiness probe: database reachable (no Telegram credentials required).

    Returns HTTP 200 when PostgreSQL is reachable, non-success otherwise.
    Internal details are never exposed to the client.
    """
    try:
        await session.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="database unavailable",
        ) from None
    return HealthResponse(status="ok", service="telegramfeed-api")
