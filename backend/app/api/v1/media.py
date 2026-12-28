"""Media endpoints: secure media delivery and historical media backfill."""

import logging
import mimetypes
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_admin
from app.core.config import get_settings
from app.core.db import get_db
from app.core.media_policy import safe_disposition
from app.core.runtime_settings import get_effective_setting
from app.models.media import Media
from app.models.sync_job import SyncJob
from app.schemas.media import MediaDTO
from app.services.audit_service import record_audit
from app.services.media_backfill_service import MediaBackfillService
from app.services.sync_service import SyncService

router = APIRouter(prefix="/media", tags=["media"])
logger = logging.getLogger("telegramfeed.media")


def _safe_disposition(mime_type: str | None) -> tuple[str, str]:
    """Backwards-compatible wrapper around the shared media policy."""
    return safe_disposition(mime_type)


def _resolve_safe_path(root: Path, relative: str) -> Path:
    """Resolve a stored relative path under root and prevent path traversal."""
    root = root.resolve()
    candidate = (root / relative).resolve()
    # Ensure candidate is within root
    if root != candidate and root not in candidate.parents:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid media path")
    return candidate


@router.get("/{file_id}", response_class=FileResponse, tags=["media"])
async def get_media(
    file_id: str,
    session: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Serve a stored media file to an authenticated user."""
    settings = get_settings()
    if not get_effective_setting("media_enabled"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Media disabled")

    result = await session.execute(select(Media).where(Media.file_id == file_id))
    media = result.scalar_one_or_none()
    if not media:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media not found")

    if not media.storage_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media file missing")

    media_root = Path(settings.media_root)
    path = _resolve_safe_path(media_root, media.storage_path)
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media file missing")

    # Enforce size limit for retrieval
    max_size_mb = get_effective_setting("media_max_size_mb")
    if path.stat().st_size > max_size_mb * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Media exceeds size limit",
        )

    stored_mime = media.mime_type or mimetypes.guess_type(path.name)[0]
    mime, disposition = _safe_disposition(stored_mime)
    filename = (media.original_name or path.name).replace("\r", "").replace("\n", "")
    response = FileResponse(
        path=path,
        media_type=mime,
        content_disposition_type=disposition,
        filename=filename,
    )
    response.headers["Cache-Control"] = "private, max-age=3600"
    # Defense in depth for anything the browser might still try to render.
    response.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response


@router.get("/{file_id}/meta", response_model=MediaDTO, tags=["media"])
async def get_media_meta(
    file_id: str,
    session: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Return public media metadata without exposing the internal storage path."""
    if not get_effective_setting("media_enabled"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Media disabled")

    result = await session.execute(select(Media).where(Media.file_id == file_id))
    media = result.scalar_one_or_none()
    if not media:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media not found")

    return MediaDTO(
        file_id=media.file_id,
        original_name=media.original_name,
        mime_type=media.mime_type,
        size_bytes=media.size_bytes,
        width=media.width,
        height=media.height,
        duration_sec=media.duration_sec,
    )


@router.post("/backfill", tags=["media"])
async def trigger_media_backfill(
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_user=Depends(require_admin),
):
    """Discover historical posts missing media links and create backfill jobs.

    Idempotent: existing jobs for the same post are not duplicated.
    Does not reset channel sync cursors or perform a destructive resync.
    A SyncJob (mode=media_backfill) is enqueued so the worker processes jobs.
    """
    service = MediaBackfillService(session)
    created = await service.discover_needing_backfill(limit=500)

    # Enqueue a worker job to process the discovered backfill jobs.
    sync_service = SyncService(session)
    existing = await session.execute(
        select(SyncJob)
        .where(
            SyncJob.mode == "media_backfill",
            SyncJob.status.in_(["pending", "running"]),
        )
        .limit(1)
    )
    if existing.scalar_one_or_none() is None:
        await sync_service.request_sync(None, mode="media_backfill")

    logger.info(
        "Manual media backfill triggered by user %s: %d new job(s)",
        getattr(current_user, "id", None),
        created,
    )
    await record_audit(
        session,
        action="media.backfill",
        user_id=current_user.id,
        target="all",
        meta={"new_jobs": created},
        ip_address=request.client.host if request.client is not None else None,
    )
    return {
        "status": "queued",
        "new_jobs": created,
        "message": f"{created} media backfill job(s) created",
    }


@router.get("/backfill/status", tags=["media"])
async def media_backfill_status(
    session: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Return media backfill statistics by job state."""
    service = MediaBackfillService(session)
    stats = await service.get_stats()
    return stats


@router.get("/backfill/jobs", tags=["media"])
async def media_backfill_jobs(
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Return recent media backfill jobs."""
    service = MediaBackfillService(session)
    jobs = await service.get_recent_jobs(limit=limit)
    return [
        {
            "id": job.id,
            "channel_id": job.channel_id,
            "post_message_id": job.post_message_id,
            "status": job.status,
            "attempts": job.attempts,
            "max_attempts": job.max_attempts,
            "error": job.error,
            "run_after": job.run_after,
            "lease_until": job.lease_until,
            "media_id": job.media_id,
            "created_at": job.created_at,
            "started_at": job.started_at,
            "finished_at": job.finished_at,
        }
        for job in jobs
    ]
