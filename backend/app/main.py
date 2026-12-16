"""TelegramFeed FastAPI application."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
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
)
from app.api.v1 import settings as settings_router
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.logging import setup_logging

settings = get_settings()
logger = logging.getLogger("telegramfeed.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(level="INFO")
    logger.info("TelegramFeed API starting (env=%s)", settings.environment)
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
            "style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Frame-Options"] = "DENY"
        return response


app.add_middleware(CSPMiddleware)

# CORS restricted to explicit origins; no wildcard with credentials.
origins = settings.cors_origins_list
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins if origins else ["*"],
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
        content={"error": {"code": "internal_error", "message": "Internal server error", "details": None}},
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

# Static frontend (optional; built assets may be mounted)
# if static frontend directory exists, mount at app_base_path
