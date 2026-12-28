"""Audit event recording helpers (no secrets in metadata)."""

from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_event import AuditEvent


async def record_audit(
    session: AsyncSession,
    *,
    action: str,
    user_id: Optional[int] = None,
    target: Optional[str] = None,
    meta: Optional[dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditEvent:
    """Persist an audit event for a security-relevant action."""
    event = AuditEvent(
        user_id=user_id,
        action=action[:100],
        target=str(target)[:255] if target is not None else None,
        meta=meta,
        ip_address=ip_address[:64] if ip_address is not None else None,
    )
    session.add(event)
    await session.commit()
    await session.refresh(event)
    return event
