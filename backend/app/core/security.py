"""Security utilities: password hashing and session tokens."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt

from app.core.config import get_settings

settings = get_settings()


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12))
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except ValueError:
        return False


def generate_session_token() -> str:
    """Generate a cryptographically random session token."""
    return secrets.token_urlsafe(48)


def hash_session_token(token: str) -> str:
    """Hash a session token before persistence/lookup (never store raw tokens)."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def compute_expires_at(ttl_seconds: Optional[int] = None) -> datetime:
    """Compute session expiration datetime (UTC)."""
    ttl = ttl_seconds or settings.session_ttl_seconds
    return datetime.now(timezone.utc) + timedelta(seconds=ttl)
