"""Health endpoints."""

from fastapi import APIRouter

from app.core.db import SessionLocal
from app.schemas.health import HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["health"])
async def health():
    return HealthResponse(status="ok")


@router.get("/health/ready", response_model=HealthResponse, tags=["health"])
async def health_ready():
    """Readiness probe: database reachable (no Telegram credentials required)."""
    async with SessionLocal() as session:
        await session.execute("SELECT 1")
    return HealthResponse(status="ok", service="telegramfeed-api")
