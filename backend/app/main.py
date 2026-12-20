"""TelegramFeed FastAPI application."""

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.v1 import (
    auth,
    categories,
    channels,
    feed,
    health,
    media,
    posts,
    search,
    sync,
    telegram,
)
from app.api.v1 import settings as settings_router
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.exceptions import AppError
from app.core.logging import setup_logging
from app.services.media_backfill_service import MediaBackfillService
from app.services.setting_service import SettingService

settings = get_settings()
logger = logging.getLogger("telegramfeed.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(level="INFO")
    logger.info("TelegramFeed API starting (env=%s)", settings.environment)
    # Seed documented default settings (idempotent, best-effort: the API must
    # still start if the database is temporarily unavailable).
    try:
        async with SessionLocal() as session:
            await SettingService(session).seed_defaults()
            # Automatically discover historical posts missing media links.
            # Idempotent and bounded: never blocks startup, never duplicates
            # jobs, and does not reset sync cursors or re-sync channels.
            await MediaBackfillService(session).auto_discover()
    except Exception as exc:
        logger.warning(
            "Settings seed / media backfill discovery skipped (database unavailable): %s", exc
        )
    yield
    logger.info("TelegramFeed API shutting down")


app = FastAPI(
    title="TelegramFeed API",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.environment != "production" else None,
    redoc_url=None,
)


class CSPMiddleware(BaseHTTPMiddleware):
    """Apply security headers including frame-ancestors for iframe embedding."""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        trusted = settings.trusted_embed_origins_list
        frame_ancestors = " ".join(f"'{origin}'" for origin in trusted) if trusted else "'none'"
        response.headers["Content-Security-Policy"] = (
            f"default-src 'self'; frame-ancestors {frame_ancestors}; "
            "object-src 'none'; base-uri 'self'; img-src 'self' data:; "
            "font-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        # X-Frame-Options must not contradict CSP frame-ancestors. When trusted
        # origins are configured, omit X-Frame-Options so CSP governs framing.
        if not trusted:
            response.headers["X-Frame-Options"] = "DENY"
        return response


app.add_middleware(CSPMiddleware)

# CORS restricted to explicit origins; never a wildcard with credentials.
# When CORS_ORIGINS is unset, allow the app's own localhost dev origins
# (the API self-hosts the frontend in production, so same-origin needs no CORS).
_DEFAULT_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]
origins = settings.cors_origins_list or _DEFAULT_CORS_ORIGINS
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {"code": "internal_error", "message": "Internal server error", "details": None}
        },
    )


v1_prefix = "/api/v1"
app.include_router(health.router, prefix=v1_prefix)
app.include_router(auth.router, prefix=v1_prefix)
app.include_router(categories.router, prefix=v1_prefix)
app.include_router(channels.router, prefix=v1_prefix)
app.include_router(feed.router, prefix=v1_prefix)
app.include_router(search.router, prefix=v1_prefix)
app.include_router(posts.router, prefix=v1_prefix)
app.include_router(media.router, prefix=v1_prefix)
app.include_router(sync.router, prefix=v1_prefix)
app.include_router(settings_router.router, prefix=v1_prefix)
app.include_router(telegram.router, prefix=v1_prefix)

# Serve the built frontend (SPA) if present, with client-side routing fallback.
# Unknown API routes are NOT served by the SPA: they fall through to a 404 JSON
# response so clients (and tests) can distinguish a missing API endpoint from the
# client-side app. Static assets are served at /assets to match the built frontend.

FRONTEND_DIST = Path(os.environ.get("FRONTEND_DIST", "/app/frontend-dist"))
if not (FRONTEND_DIST / "index.html").exists():
    # dev fallback: repository frontend/dist
    _dev = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
    if (_dev / "index.html").exists():
        FRONTEND_DIST = _dev


def _mount_frontend() -> None:
    if not (FRONTEND_DIST / "index.html").exists():
        return
    assets = FRONTEND_DIST / "assets"
    if assets.exists():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        # API paths that did not match a router must 404, never return index.html.
        if full_path.startswith("api/") or full_path.startswith("/api/"):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")


_mount_frontend()
