"""Small in-process fixed-window rate limiter for auth endpoints."""

from __future__ import annotations

import threading
import time
from collections import deque

from fastapi import HTTPException, status


class FixedWindowRateLimiter:
    """Thread-safe sliding-window limiter keyed by an arbitrary string."""

    def __init__(self, max_keys: int = 10000) -> None:
        self._events: dict[str, deque[float]] = {}
        self._lock = threading.Lock()
        self._max_keys = max_keys

    def check(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        """Record an attempt and return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            if len(self._events) > self._max_keys:
                self._prune_locked(now, window_seconds)
            events = self._events.setdefault(key, deque())
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= limit:
                retry_after = int(window_seconds - (now - events[0])) + 1
                return False, max(retry_after, 1)
            events.append(now)
            return True, 0

    def reset(self, key: str) -> None:
        with self._lock:
            self._events.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._events.clear()

    def _prune_locked(self, now: float, window_seconds: int) -> None:
        cutoff = now - window_seconds
        stale = [k for k, events in self._events.items() if not events or events[-1] <= cutoff]
        for key in stale:
            self._events.pop(key, None)


auth_rate_limiter = FixedWindowRateLimiter()


def enforce_auth_rate_limit(key: str, *, limit: int | None = None) -> None:
    """Raise HTTP 429 when *key* exceeds the configured auth rate limit."""
    from app.core.config import get_settings

    s = get_settings()
    allowed, retry_after = auth_rate_limiter.check(
        key,
        limit or s.auth_rate_limit_attempts,
        s.auth_rate_limit_window_seconds,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )
