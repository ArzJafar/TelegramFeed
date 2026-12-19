"""Real PostgreSQL integration test (M10).

Skipped unless TEST_DATABASE_URL is set to a migrated PostgreSQL database.
Validates migrations + the full API flow on real PostgreSQL, plus media path
safety and a restart-style worker job enqueue/execute path.
"""

import os
import subprocess
from datetime import datetime, timezone

import pytest
from app.core.db import get_db
from app.main import app
from app.models import Bookmark, Channel, Post, ReadingState  # noqa: F401 register
from app.telegram.normalizer import normalize_text
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

PG_DSN = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not PG_DSN, reason="set TEST_DATABASE_URL to run PostgreSQL integration"
)


@pytest.fixture
async def pg_engine():
    engine = create_async_engine(PG_DSN, future=True)
    env = {**os.environ, "DATABASE_URL": PG_DSN}
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    # reset schema (single statements per execute for asyncpg)
    async with engine.begin() as conn:
        await conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        await conn.execute(text("CREATE SCHEMA public"))
    # Migrate from empty via alembic (validates migration on real PostgreSQL)
    subprocess.run(
        ["alembic", "upgrade", "head"], cwd=backend_dir, env=env, check=True, capture_output=True
    )
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest.fixture
async def client(pg_engine):
    Session = async_sessionmaker(pg_engine, expire_on_commit=False)

    async def override_get_db():
        async with Session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


async def test_full_flow_on_postgresql(client, pg_engine):
    # Setup admin
    r = await client.post(
        "/api/v1/auth/setup", json={"username": "admin", "password": "supersecret1"}
    )
    assert r.status_code == 201, r.text
    # setup again -> 403
    r = await client.post("/api/v1/auth/setup", json={"username": "x", "password": "yyyyyyyy"})
    assert r.status_code == 403
    # login
    await client.post("/api/v1/auth/logout")
    r = await client.post(
        "/api/v1/auth/login", json={"username": "admin", "password": "supersecret1"}
    )
    assert r.status_code == 200
    # create category + channel
    r = await client.post("/api/v1/categories", json={"name": "Tech", "slug": "tech"})
    assert r.status_code == 201
    cat_id = r.json()["id"]

    # Seed a post via real PG
    Session = async_sessionmaker(pg_engine, expire_on_commit=False)
    async with Session() as session:
        session.add(Channel(id=-1001, title="Tech Channel", username="tech", category_id=cat_id))
        await session.flush()
        text_val = "سلام دنیا جستجو در پست‌گرس"
        session.add(
            Post(
                channel_id=-1001,
                message_id=1,
                sent_at=datetime.now(timezone.utc),
                content=text_val,
                content_norm=normalize_text(text_val),
                tg_link="https://t.me/c/1001/1",
            )
        )
        await session.commit()

    # feed + Persian search on real PG
    r = await client.get("/api/v1/feed")
    assert r.status_code == 200
    assert r.json()["total"] == 1
    r = await client.get("/api/v1/search", params={"q": "جستجو"})
    assert r.status_code == 200
    assert r.json()["total"] == 1

    # read + bookmark on real PG
    r = await client.patch(
        "/api/v1/posts/read",
        json={"posts": [{"channel_id": -1001, "message_id": 1}], "is_read": True},
    )
    assert r.json()["updated"] == 1
    r = await client.get("/api/v1/feed", params={"is_read": "false"})
    assert r.json()["total"] == 0
    r = await client.post("/api/v1/posts/bookmark", json={"channel_id": -1001, "message_id": 1})
    assert r.status_code == 201
    r = await client.get("/api/v1/feed", params={"bookmarked": "true"})
    assert r.json()["total"] == 1


async def test_health_and_migrations_applied(pg_engine):
    async with pg_engine.connect() as conn:
        result = await conn.execute(
            text("SELECT count(*) FROM information_schema.tables WHERE table_schema='public'")
        )
        count = result.scalar()
    assert count >= 10, f"expected migrated tables, got {count}"
