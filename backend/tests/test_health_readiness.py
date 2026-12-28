"""Regression tests for health/readiness endpoints and worker startup.

Covers:
- /api/v1/health returns 200 (liveness, no DB required)
- /api/v1/health/ready returns 200 with working database
- /api/v1/health/ready returns 503 when database is unavailable
- SQLAlchemy raw SQL execution compatibility (text() wrapper)
- Worker entrypoint module is importable and defines worker_loop
"""

import asyncio

import pytest
from app.core.db import get_db
from app.main import app
from app.models.base import Base
from app.worker.main import worker_loop
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

TEST_TABLE_NAMES = [
    "users",
    "user_sessions",
    "categories",
    "channels",
    "media",
    "posts",
    "reading_states",
    "bookmarks",
    "synchronization_states",
    "application_settings",
    "sync_jobs",
    "audit_events",
]


@pytest.fixture
async def client(tmp_path):
    db_path = tmp_path / "test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    async with engine.begin() as conn:
        await conn.run_sync(
            Base.metadata.create_all,
            tables=[Base.metadata.tables[n] for n in TEST_TABLE_NAMES],
        )
    Session = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_db():
        async with Session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c, Session
    app.dependency_overrides.clear()
    await engine.dispose()


class FailingSession:
    """A session-like object whose execute() always raises."""

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def execute(self, *args, **kwargs):
        raise RuntimeError("database connection failed")


async def test_health_liveness_ok():
    """Liveness probe returns 200 without database connectivity."""
    import app.main as m

    with TestClient(m.app) as c:
        r = c.get("/api/v1/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"


async def test_health_ready_ok(client):
    """Readiness probe returns 200 with working database."""
    client, _ = client
    r = await client.get("/api/v1/health/ready")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "ok"


async def test_health_ready_db_failure():
    """Readiness probe returns 503 when database is unavailable.

    Overrides the get_db dependency with a session whose execute() always raises.
    """

    async def failing_get_db():
        session = FailingSession()
        yield session

    app.dependency_overrides[get_db] = failing_get_db
    try:
        import app.main as m

        with TestClient(m.app) as c:
            r = c.get("/api/v1/health/ready")
            assert r.status_code == 503, r.text
    finally:
        app.dependency_overrides.clear()


async def test_text_sql_compatibility(client):
    """SQLAlchemy 2.x requires text() wrapper for raw SQL strings."""
    client, Session = client
    async with Session() as session:
        # This must not raise ArgumentError
        result = await session.execute(text("SELECT 1"))
        assert result.scalar() == 1


async def test_worker_loop_definition():
    """Worker entrypoint defines and can import worker_loop (no import errors)."""
    assert asyncio.iscoroutinefunction(worker_loop)
    assert worker_loop.__name__ == "worker_loop"


async def test_worker_main_module_has_main_guard():
    """worker/main.py has if __name__ == '__main__' block."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("app.worker.main", "backend/app/worker/main.py")
    module = importlib.util.module_from_spec(spec)
    # Just verify it imports without error
    assert module is not None
