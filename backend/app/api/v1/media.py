"""Media endpoints: secure media delivery."""

import mimetypes
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.db import get_db
from app.models.media import Media

router = APIRouter(prefix="/media", tags=["media"])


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
    current_user = Depends(get_current_user),
):
    """Serve a stored media file to an authenticated user."""
    settings = get_settings()
    if not settings.media_enabled:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Media disabled")

    result = await session.execute(select(Media).where(Media.file_id == file_id))
    media = result.scalar_one_or_none()
    if not media:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media not found")

    media_root = Path(settings.media_root)
    path = _resolve_safe_path(media_root, media.storage_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media file missing")

    # Enforce size limit for retrieval
    if path.stat().st_size > settings.media_max_size_mb * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Media exceeds size limit",
        )

    mime = media.mime_type or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return FileResponse(
        path=path,
        media_type=mime,
        content_disposition_type="inline",
        filename=media.original_name or path.name,
    )
