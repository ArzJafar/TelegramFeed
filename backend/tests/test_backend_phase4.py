"""Phase 4 backend regression tests: API/DB alignment, validation, settings, audit."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from app import models
from app.core.db import get_db
from app.core.rate_limit import auth_rate_limiter
from app.core.runtime_settings import clear_runtime_overrides
from app.main import app
from app.models.audit_event import AuditEvent
from app.models.base import Base
from app.models.bookmark import Bookmark
from app.models.category import Category
from app.models.channel import Channel
from app.models.media import Media
from app.models.media_backfill_job import MediaBackfillJob
from app.models.post import Post
from app.models.post_media import PostMedia
from app.models.reading_state import ReadingState
from app.models.sync_job import SyncJob
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ALL_TABLES = list(Base.metadata.tables.values())


@pytest.fixture(autouse=True)
def _reset_runtime_settings():
    clear_runtime_overrides()
    auth_rate_limiter.clear()
    yield
    clear_runtime_overrides()
    auth_rate_limiter.clear()


@pytest.fixture
async def env(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'phase4.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all, tables=ALL_TABLES)
    Session = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_db():
        async with Session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, Session, engine
    app.dependency_overrides.clear()
    await engine.dispose()


async def _setup_admin(client: AsyncClient) -> None:
    r = await client.post(
        "/api/v1/auth/setup", json={"username": "admin", "password": "supersecret1"}
    )
    assert r.status_code == 201, r.text


def _add_channel(session, **kwargs) -> Channel:
    defaults = {
        "telegram_id": -1001,
        "title": "Channel",
        "username": "channel",
        "url": "https://t.me/channel",
        "source": "mtproto",
    }
    defaults.update(kwargs)
    channel = Channel(**defaults)
    session.add(channel)
    return channel


# ---------------------------------------------------------------------------
# API-07: model/migration alignment
# ---------------------------------------------------------------------------


def test_models_align_with_postgresql_schema_types_and_constraints():
    pg = postgresql.dialect()
    lite = sqlite.dialect()

    assert Channel.__table__.c.id.type.compile(dialect=pg) == "BIGINT"
    assert Channel.__table__.c.id.type.compile(dialect=lite) == "INTEGER"
    assert Channel.__table__.c.source.default.arg == "web"
    assert Channel.__table__.c.source.server_default.arg == "web"
    channel_indexes = {ix.name for ix in Channel.__table__.indexes}
    assert "ck_channels_source" in {c.name for c in Channel.__table__.constraints}
    assert "ix_channels_telegram_id" not in channel_indexes

    post_indexes = {ix.name for ix in Post.__table__.indexes}
    assert Post.__table__.c.media_file_id.type.compile(dialect=pg) == "BIGINT"
    assert "ix_posts_content_norm" in post_indexes
    assert "ix_posts_sent_at" in post_indexes

    category_indexes = {ix.name for ix in Category.__table__.indexes}
    assert "uq_categories_slug" in {c.name for c in Category.__table__.constraints}
    assert "ix_categories_slug" not in category_indexes
    assert "ix_categories_user_id" in category_indexes

    assert "uq_user_sessions_token" in {c.name for c in models.UserSession.__table__.constraints}

    backfill_indexes = {ix.name: ix for ix in MediaBackfillJob.__table__.indexes}
    assert backfill_indexes["uq_media_backfill_jobs_channel_message"].unique
    assert "ix_media_backfill_jobs_channel_id" in backfill_indexes
    assert "ix_media_backfill_jobs_post_message_id" in backfill_indexes

    sync_fks = list(SyncJob.__table__.c.channel_id.foreign_keys)
    assert len(sync_fks) == 1
    assert sync_fks[0].column.table.name == "channels"
    assert sync_fks[0].ondelete == "SET NULL"
    assert "ix_sync_jobs_status_created" in {ix.name for ix in SyncJob.__table__.indexes}

    meta_type = AuditEvent.__table__.c.meta.type
    assert meta_type.dialect_impl(pg).compile(dialect=pg) == "JSONB"
    assert meta_type.dialect_impl(lite).compile(dialect=lite) in {"JSON", "TEXT"}


# ---------------------------------------------------------------------------
# API-01 / API-02: query validation and empty normalized search
# ---------------------------------------------------------------------------


async def test_feed_rejects_invalid_sort_and_dates_and_accepts_allowlisted_sort(env):
    client, _Session, _ = env
    await _setup_admin(client)

    r = await client.get("/api/v1/feed", params={"sort": "password"})
    assert r.status_code == 422
    r = await client.get("/api/v1/search", params={"q": "x", "sort": "-evil"})
    assert r.status_code == 422
    r = await client.get("/api/v1/feed", params={"start_date": "not-a-date"})
    assert r.status_code == 422
    r = await client.get("/api/v1/feed", params={"end_date": "not-a-date"})
    assert r.status_code == 422
    r = await client.get("/api/v1/feed", params={"sort": "-views"})
    assert r.status_code == 200
    r = await client.get("/api/v1/feed", params={"start_date": "2026-01-01T00:00:00Z"})
    assert r.status_code == 200


async def test_search_punctuation_only_query_returns_empty(env):
    client, Session, _ = env
    await _setup_admin(client)
    async with Session() as session:
        channel = _add_channel(session)
        session.add(channel)
        await session.flush()
        session.add(
            Post(
                channel_id=channel.id,
                message_id=1,
                sent_at=datetime.now(timezone.utc),
                content="hello world",
                content_norm="hello world",
            )
        )
        await session.commit()

    r = await client.get("/api/v1/search", params={"q": "!!! ??? ..."})
    assert r.status_code == 200
    assert r.json()["items"] == []
    assert r.json()["total"] == 0


# ---------------------------------------------------------------------------
# API-03: page-scoped relation loading
# ---------------------------------------------------------------------------


async def test_feed_and_search_scope_relations_to_page_post_keys(env):
    client, Session, engine = env
    await _setup_admin(client)
    async with Session() as session:
        channel = _add_channel(session)
        session.add(channel)
        await session.flush()
        media = Media(
            file_id="m1",
            original_name="a.jpg",
            mime_type="image/jpeg",
            storage_path="1/a.jpg",
            channel_id=channel.id,
        )
        session.add(media)
        await session.flush()
        for msg_id in (1, 2):
            session.add(
                Post(
                    channel_id=channel.id,
                    message_id=msg_id,
                    sent_at=datetime(2026, 1, msg_id, tzinfo=timezone.utc),
                    content=f"post {msg_id}",
                    content_norm=f"post {msg_id}",
                    media_type="photo",
                    media_file_id=media.id,
                )
            )
            await session.flush()
            session.add(
                PostMedia(
                    channel_id=channel.id,
                    message_id=msg_id,
                    position=0,
                    media_id=media.id,
                )
            )
        session.add(ReadingState(user_id=1, channel_id=channel.id, message_id=1, is_read=True))
        session.add(Bookmark(user_id=1, channel_id=channel.id, message_id=1))
        await session.commit()

    statements: list[str] = []

    def capture(_conn, _cursor, statement, _params, _context, _executemany):
        statements.append(statement)

    event.listen(engine.sync_engine, "before_cursor_execute", capture)
    try:
        r = await client.get("/api/v1/feed", params={"page_size": 1, "sort": "-sent_at"})
        assert r.status_code == 200
        body = r.json()
        assert [item["message_id"] for item in body["items"]] == [2]
        assert body["items"][0]["is_read"] is False
        assert body["items"][0]["is_bookmarked"] is False

        r = await client.get("/api/v1/search", params={"q": "post", "page_size": 1})
        assert r.status_code == 200
        assert len(r.json()["items"]) == 1
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", capture)

    def scoped_selects(table: str) -> list[str]:
        return [
            s
            for s in statements
            if s.lstrip().upper().startswith("SELECT") and f"FROM {table}" in s
        ]

    for table in ("post_media", "reading_states", "bookmarks"):
        queries = scoped_selects(table)
        assert queries, f"expected a {table} relation query"
        assert all("message_id" in q.split("WHERE", 1)[-1] for q in queries), queries


# ---------------------------------------------------------------------------
# API-04: sync status source and category name
# ---------------------------------------------------------------------------


async def test_sync_status_reports_actual_source_and_category_name(env):
    client, Session, _ = env
    await _setup_admin(client)
    async with Session() as session:
        category = Category(name="News", slug="news")
        session.add(category)
        await session.flush()
        web = _add_channel(
            session,
            telegram_id=-101,
            username="public",
            title="Public",
            url="https://t.me/public",
            source="web",
            category_id=category.id,
        )
        private = _add_channel(
            session,
            telegram_id=None,
            username="joinchat-abc",
            title="Private",
            url="https://t.me/+abc",
            source="mtproto",
            category_id=None,
        )
        session.add_all([web, private])
        await session.commit()

    r = await client.get("/api/v1/sync/status")
    assert r.status_code == 200
    by_title = {c["title"]: c for c in r.json()["channels"]}
    assert by_title["Public"]["source"] == "web"
    assert by_title["Public"]["category_name"] == "News"
    assert by_title["Private"]["source"] == "mtproto"
    assert by_title["Private"]["category_name"] is None


# ---------------------------------------------------------------------------
# API-05 / API-08: channel validation, explicit nulls, delete semantics
# ---------------------------------------------------------------------------


async def test_channel_category_validation_and_explicit_null_updates(env):
    client, Session, _ = env
    await _setup_admin(client)

    r = await client.post(
        "/api/v1/channels",
        json={"username": "somepublicchannel", "category_id": 9999},
    )
    assert r.status_code == 400
    assert "Category" in r.json()["detail"]

    async with Session() as session:
        category = Category(name="Tech", slug="tech")
        session.add(category)
        await session.commit()
        category_id = category.id

    r = await client.post(
        "/api/v1/channels",
        json={
            "username": "somepublicchannel",
            "category_id": category_id,
            "description": "desc",
        },
    )
    assert r.status_code == 201, r.text
    channel_id = r.json()["id"]
    assert r.json()["source"] == "web"

    r = await client.patch(f"/api/v1/channels/{channel_id}", json={"category_id": 12345})
    assert r.status_code == 400

    for field in ("title", "is_enabled", "sync_auto", "sync_history_limit"):
        r = await client.patch(f"/api/v1/channels/{channel_id}", json={field: None})
        assert r.status_code == 422, (field, r.text)

    r = await client.patch(f"/api/v1/channels/{channel_id}", json={"category_id": None})
    assert r.status_code == 200
    assert r.json()["category_id"] is None
    r = await client.patch(f"/api/v1/channels/{channel_id}", json={"description": None})
    assert r.status_code == 200
    assert r.json()["description"] is None

    r = await client.get("/api/v1/sync/jobs", params={"limit": 1000})
    assert r.status_code == 422
    r = await client.get("/api/v1/media/backfill/jobs", params={"limit": 1000})
    assert r.status_code == 422


async def test_channel_delete_semantics_preserve_media_and_jobs(env):
    client, Session, _ = env
    await _setup_admin(client)
    async with Session() as session:
        category = Category(name="Tech", slug="tech")
        session.add(category)
        await session.flush()
        channel = _add_channel(
            session,
            telegram_id=-202,
            username="deleteme",
            title="Delete Me",
            category_id=category.id,
            source="web",
        )
        session.add(channel)
        await session.flush()
        media = Media(
            file_id="del-media",
            original_name="x.jpg",
            mime_type="image/jpeg",
            storage_path="202/x.jpg",
            channel_id=channel.id,
        )
        session.add(media)
        await session.flush()
        session.add(
            Post(
                channel_id=channel.id,
                message_id=1,
                sent_at=datetime.now(timezone.utc),
                content="post",
                media_type="photo",
                media_file_id=media.id,
            )
        )
        await session.flush()
        session.add(PostMedia(channel_id=channel.id, message_id=1, position=0, media_id=media.id))
        session.add(ReadingState(user_id=1, channel_id=channel.id, message_id=1, is_read=True))
        session.add(Bookmark(user_id=1, channel_id=channel.id, message_id=1))
        session.add(SyncJob(channel_id=channel.id, mode="manual", status="ok"))
        session.add(MediaBackfillJob(channel_id=channel.id, post_message_id=1))
        await session.commit()
        channel_id = channel.id
        category_id = category.id

    r = await client.delete(f"/api/v1/channels/{channel_id}")
    assert r.status_code == 204

    async with Session() as session:
        assert await session.get(Channel, channel_id) is None
        assert (await session.execute(select(Post))).scalars().all() == []
        assert (await session.execute(select(PostMedia))).scalars().all() == []
        assert (await session.execute(select(ReadingState))).scalars().all() == []
        assert (await session.execute(select(Bookmark))).scalars().all() == []
        assert (await session.execute(select(MediaBackfillJob))).scalars().all() == []
        media = (await session.execute(select(Media))).scalar_one()
        assert media.channel_id is None
        job = (await session.execute(select(SyncJob))).scalar_one()
        assert job.channel_id is None
        category = await session.get(Category, category_id)
        assert category is not None

    # Category delete detaches channels instead of deleting or guessing a category.
    async with Session() as session:
        ch = _add_channel(
            session, telegram_id=-203, username="cat-ch", title="Cat Ch", category_id=category_id
        )
        session.add(ch)
        await session.commit()
        ch_id = ch.id
    r = await client.delete(f"/api/v1/categories/{category_id}")
    assert r.status_code == 204
    async with Session() as session:
        ch = await session.get(Channel, ch_id)
        assert ch is not None and ch.category_id is None


# ---------------------------------------------------------------------------
# API-06: settings validation and runtime application
# ---------------------------------------------------------------------------


async def test_settings_validation_runtime_override_and_precedence(env):
    client, Session, _ = env
    await _setup_admin(client)

    r = await client.get("/api/v1/settings")
    assert r.status_code == 200
    keys = {s["key"] for s in r.json()}
    assert "media_enabled" in keys
    assert "api_hash" not in keys
    assert "secret_key" not in keys

    r = await client.patch("/api/v1/settings/secret_key", json={"value": "x"})
    assert r.status_code == 400
    r = await client.patch("/api/v1/settings/media_enabled", json={"value": "maybe"})
    assert r.status_code == 422
    r = await client.patch("/api/v1/settings/media_max_size_mb", json={"value": "0"})
    assert r.status_code == 422
    r = await client.patch(
        "/api/v1/settings/trusted_embed_origins",
        json={"value": "https://evil.example.com/path"},
    )
    assert r.status_code == 422

    async with Session() as session:
        channel = _add_channel(session)
        session.add(channel)
        await session.flush()
        session.add(
            Media(
                file_id="runtime-media",
                original_name="a.jpg",
                mime_type="image/jpeg",
                storage_path="x/a.jpg",
                channel_id=channel.id,
            )
        )
        await session.commit()

    r = await client.patch("/api/v1/settings/media_enabled", json={"value": "false"})
    assert r.status_code == 200
    assert r.json()["value"] == "false"
    r = await client.get("/api/v1/media/runtime-media/meta")
    assert r.status_code == 403

    r = await client.patch("/api/v1/settings/media_enabled", json={"value": "true"})
    assert r.status_code == 200
    r = await client.get("/api/v1/media/runtime-media/meta")
    assert r.status_code == 200

    r = await client.patch(
        "/api/v1/settings/trusted_embed_origins",
        json={"value": "https://embed.example.com"},
    )
    assert r.status_code == 200
    r = await client.get("/api/v1/auth/status")
    assert "frame-ancestors https://embed.example.com" in r.headers["content-security-policy"]

    # Clearing the DB override returns to the env/config baseline.
    r = await client.patch("/api/v1/settings/trusted_embed_origins", json={"value": None})
    assert r.status_code == 200
    r = await client.get("/api/v1/auth/status")
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"] or (
        "https://embed.example.com" not in r.headers["content-security-policy"]
    )


# ---------------------------------------------------------------------------
# API-09: audit events for auth and admin actions
# ---------------------------------------------------------------------------


async def test_audit_events_recorded_for_auth_admin_and_settings(env):
    client, Session, _ = env
    await _setup_admin(client)

    r = await client.post(
        "/api/v1/auth/login", json={"username": "admin", "password": "wrong-password"}
    )
    assert r.status_code == 401
    r = await client.post(
        "/api/v1/auth/login", json={"username": "admin", "password": "supersecret1"}
    )
    assert r.status_code == 200

    r = await client.post("/api/v1/categories", json={"name": "News", "slug": "news"})
    assert r.status_code == 201
    category_id = r.json()["id"]
    r = await client.patch(f"/api/v1/categories/{category_id}", json={"name": "World"})
    assert r.status_code == 200
    r = await client.post("/api/v1/channels", json={"username": "auditpublic"})
    assert r.status_code == 201
    channel_id = r.json()["id"]
    r = await client.patch(f"/api/v1/channels/{channel_id}", json={"description": "x"})
    assert r.status_code == 200
    r = await client.post(f"/api/v1/channels/{channel_id}/sync")
    assert r.status_code == 200
    r = await client.delete(f"/api/v1/channels/{channel_id}")
    assert r.status_code == 204
    r = await client.delete(f"/api/v1/categories/{category_id}")
    assert r.status_code == 204
    r = await client.post("/api/v1/sync/reconcile")
    assert r.status_code == 200
    r = await client.post("/api/v1/media/backfill")
    assert r.status_code == 200
    r = await client.patch("/api/v1/settings/sync_history_limit", json={"value": "75"})
    assert r.status_code == 200
    r = await client.post(
        "/api/v1/telegram/setup",
        json={"api_id": 12345, "api_hash": "super-secret-api-hash"},
    )
    assert r.status_code == 200, r.text
    r = await client.post("/api/v1/auth/logout")
    assert r.status_code == 200

    async with Session() as session:
        events = (await session.execute(select(AuditEvent))).scalars().all()
    actions = {e.action for e in events}
    expected = {
        "auth.setup",
        "auth.login_failed",
        "auth.login",
        "auth.logout",
        "category.create",
        "category.update",
        "category.delete",
        "channel.create",
        "channel.update",
        "channel.sync",
        "channel.delete",
        "media.backfill",
        "sync.reconcile",
        "settings.update",
        "telegram.setup",
    }
    assert expected.issubset(actions), sorted(actions)
    for ev in events:
        assert "super-secret-api-hash" not in str(ev.meta)
        assert "supersecret1" not in str(ev.meta)
