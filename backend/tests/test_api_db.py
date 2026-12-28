"""Database-backed API integration test (SQLite file).

Exercises the real API: setup admin -> login -> me -> create channel ->
seed a post -> feed returns it -> mark read/bookmark -> search.
Overrides get_db with a SQLite engine; no PostgreSQL required.
"""

from datetime import datetime, timezone

import pytest
from app.core.db import get_db
from app.main import app
from app.models import (  # noqa: F401  register
    Bookmark,
    Category,
    Channel,
    Post,
    ReadingState,
    User,
)
from app.models.base import Base
from app.telegram.normalizer import normalize_text
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

TEST_TABLE_NAMES = [
    "users",
    "user_sessions",
    "categories",
    "channels",
    "media",
    "posts",
    "post_media",
    "reading_states",
    "bookmarks",
    "synchronization_states",
    "application_settings",
    "sync_jobs",  # exclude audit_events (JSONB PG-only)
]


@pytest.fixture
async def client(tmp_path):
    db_path = tmp_path / "test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    async with engine.begin() as conn:
        await conn.run_sync(
            Base.metadata.create_all, tables=[Base.metadata.tables[n] for n in TEST_TABLE_NAMES]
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


async def test_full_flow(client):
    client, Session = client

    # 0. First-run status says setup is required
    r = await client.get("/api/v1/auth/status")
    assert r.status_code == 200, r.text
    assert r.json() == {"setup_required": True}

    # 1. Setup admin
    r = await client.post(
        "/api/v1/auth/setup", json={"username": "admin", "password": "supersecret1"}
    )
    assert r.status_code == 201, r.text
    assert r.json()["user"]["username"] == "admin"

    # 1b. First-run status now says setup is complete
    r = await client.get("/api/v1/auth/status")
    assert r.status_code == 200, r.text
    assert r.json() == {"setup_required": False}

    # 2. Setup again -> 403
    r = await client.post("/api/v1/auth/setup", json={"username": "x", "password": "yyyyyyyy"})
    assert r.status_code == 403

    # 3. Logout, login
    await client.post("/api/v1/auth/logout")
    r = await client.post(
        "/api/v1/auth/login", json={"username": "admin", "password": "supersecret1"}
    )
    assert r.status_code == 200, r.text
    assert r.json()["user"]["username"] == "admin"

    # 4. /auth/me
    r = await client.get("/api/v1/auth/me")
    assert r.status_code == 200
    assert r.json()["role"] == "admin"

    # 5. Create category
    r = await client.post("/api/v1/categories", json={"name": "Tech", "slug": "tech"})
    assert r.status_code == 201, r.text
    cat_id = r.json()["id"]

    # 6. Seed channel + post directly via the same DB
    async with Session() as session:
        channel = Channel(
            telegram_id=-1001, title="Tech Channel", username="tech", category_id=cat_id
        )
        session.add(channel)
        await session.flush()
        channel_id = channel.id
        text = "سلام دنیا این یک تست است"
        session.add(
            Post(
                channel_id=channel_id,
                message_id=1,
                sent_at=datetime.now(timezone.utc),
                content=text,
                content_norm=normalize_text(text),
                tg_link="https://t.me/c/1001/1",
            )
        )
        await session.commit()

    # 7. Feed returns the seeded post
    r = await client.get("/api/v1/feed")
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 1
    assert data["items"][0]["content"] == text
    assert data["items"][0]["channel"]["title"] == "Tech Channel"

    # 8. Search finds it (Persian normalized)
    r = await client.get("/api/v1/search", params={"q": "دنیا"})
    assert r.status_code == 200
    assert r.json()["total"] == 1

    # 9. Mark read
    r = await client.patch(
        "/api/v1/posts/read",
        json={"posts": [{"channel_id": channel_id, "message_id": 1}], "is_read": True},
    )
    assert r.status_code == 200
    assert r.json()["updated"] == 1

    # 10. Unread filter now excludes it
    r = await client.get("/api/v1/feed", params={"is_read": "false"})
    assert r.json()["total"] == 0

    # 11. Bookmark
    r = await client.post(
        "/api/v1/posts/bookmark", json={"channel_id": channel_id, "message_id": 1}
    )
    assert r.status_code == 201
    r = await client.get("/api/v1/feed", params={"bookmarked": "true"})
    assert r.json()["total"] == 1

    # 12. Unbookmark
    r = await client.request(
        "DELETE", "/api/v1/posts/bookmark", json={"channel_id": channel_id, "message_id": 1}
    )
    assert r.status_code == 200
    r = await client.get("/api/v1/feed", params={"bookmarked": "true"})
    assert r.json()["total"] == 0
