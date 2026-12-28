"""API tests for public web channels and ordered post media."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from app.core.db import get_db
from app.main import app
from app.models import (  # noqa: F401 - register
    Bookmark,
    Category,
    Channel,
    Media,
    Post,
    PostMedia,
    ReadingState,
    User,
)
from app.models.base import Base
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

TABLES = [
    Base.metadata.tables[name]
    for name in (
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
        "sync_jobs",
        "audit_events",
    )
]


@pytest.fixture
async def client(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'api.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all, tables=TABLES)
    Session = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_db():
        async with Session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        r = await c.post(
            "/api/v1/auth/setup", json={"username": "admin", "password": "supersecret1"}
        )
        assert r.status_code == 201, r.text
        yield c, Session
    app.dependency_overrides.clear()
    await engine.dispose()


async def test_add_public_channel_defaults_to_web_without_telegram(client):
    api, _Session = client
    r = await api.post(
        "/api/v1/channels",
        json={"username": "https://t.me/s/Linuxor/", "sync_history_limit": 200},
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["username"] == "linuxor"
    assert data["url"] == "https://t.me/linuxor"
    assert data["source"] == "web"

    # Duplicate normalization is rejected as conflict.
    r = await api.post("/api/v1/channels", json={"username": "@LINUXOR"})
    assert r.status_code == 409

    r = await api.post("/api/v1/channels", json={"username": "not a valid name!"})
    assert r.status_code == 400


async def test_private_invite_link_remains_mtproto(client):
    api, _Session = client
    r = await api.post("/api/v1/channels", json={"username": "https://t.me/+AbCdEf123"})
    assert r.status_code == 201, r.text
    assert r.json()["source"] == "mtproto"

    r = await api.post("/api/v1/channels", json={"username": "t.me/joinchat/AbCdEf"})
    assert r.status_code == 201, r.text
    assert r.json()["source"] == "mtproto"


async def test_feed_returns_ordered_media_items_and_legacy_media(client):
    api, Session = client
    async with Session() as session:
        channel = Channel(
            title="Linuxor",
            username="linuxor",
            source="web",
            avatar_url="https://cdn4.telesco.pe/file/avatar.jpg",
        )
        session.add(channel)
        await session.flush()
        channel_id = channel.id
        session.add(
            Post(
                channel_id=channel_id,
                message_id=1,
                sent_at=datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc),
                content="<p>album</p>",
                content_norm="album",
                media_type="photo",
                tg_link="https://t.me/linuxor/1",
            )
        )
        await session.flush()
        media_ids = []
        for pos in range(3):
            media = Media(
                file_id=f"web:{channel_id}:1:{pos}",
                original_name=f"1-{pos}",
                mime_type="image/png",
                storage_path=f"{channel_id}/web-1-{pos}.png",
                size_bytes=10,
                channel_id=channel_id,
            )
            session.add(media)
            await session.flush()
            media_ids.append(media.id)
            session.add(
                PostMedia(
                    channel_id=channel_id,
                    message_id=1,
                    position=pos,
                    media_id=media.id,
                )
            )
        post = await session.get(Post, {"channel_id": channel_id, "message_id": 1})
        post.media_file_id = media_ids[0]
        await session.commit()

    r = await api.get("/api/v1/feed")
    assert r.status_code == 200, r.text
    item = r.json()["items"][0]
    assert item["media"]["file_id"] == f"web:{channel_id}:1:0"
    assert [m["file_id"] for m in item["media_items"]] == [
        f"web:{channel_id}:1:{pos}" for pos in range(3)
    ]
    assert item["media_list"] == item["media_items"]
    assert item["channel"]["source"] == "web"
    assert "storage_path" not in item["media_items"][0]

    r = await api.get("/api/v1/search", params={"q": "album"})
    assert r.status_code == 200, r.text
    result = r.json()["items"][0]
    assert [m["file_id"] for m in result["media_items"]] == [
        f"web:{channel_id}:1:{pos}" for pos in range(3)
    ]
