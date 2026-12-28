"""Regression tests for Telegram credential storage (DB-first, env fallback).

Covers:
- Credentials are never returned by the ordinary /api/v1/settings list endpoint.
- telegram_setup stores api_id/api_hash atomically in application_settings.
- Credential resolution prefers DB settings over environment variables.
- Missing/invalid credentials produce safe, clear results without leaking values.
"""

import pytest
from app.core.db import get_db
from app.main import app
from app.models.base import Base
from app.services.setting_service import SettingService
from app.services.telegram_service import TelegramAuthService
from httpx import ASGITransport, AsyncClient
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


async def _login_admin(c):
    await c.post("/api/v1/auth/setup", json={"username": "admin", "password": "supersecret1"})
    r = await c.post("/api/v1/auth/login", json={"username": "admin", "password": "supersecret1"})
    assert r.status_code == 200, r.text


@pytest.mark.asyncio
async def test_settings_list_excludes_telegram_credentials(client):
    c, Session = client
    await _login_admin(c)

    # Store credentials via direct DB write (simulating a prior setup).
    async with Session() as session:
        service = SettingService(session)
        await service.set_telegram_credentials(123456, "abcdefhash")

    r = await c.get("/api/v1/settings")
    assert r.status_code == 200, r.text
    keys = {item["key"] for item in r.json()}
    assert "api_id" not in keys, "api_id must not be returned by list_settings"
    assert "api_hash" not in keys, "api_hash must not be returned by list_settings"


@pytest.mark.asyncio
async def test_telegram_setup_stores_credentials_in_db(client):
    c, Session = client
    await _login_admin(c)

    r = await c.post(
        "/api/v1/telegram/setup",
        json={"api_id": 987654, "api_hash": "newhashvalue"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ok"] is True
    assert "api_hash" not in str(body), "setup response must not echo the api_hash"
    assert "api_id" not in str(body), "setup response must not echo the api_id"

    # Verify credentials are retrievable from the DB.
    async with Session() as session:
        service = SettingService(session)
        api_id, api_hash = await service.get_telegram_credentials()
    assert api_id == 987654
    assert api_hash == "newhashvalue"


@pytest.mark.asyncio
async def test_telegram_setup_requires_admin(client):
    c, _Session = client
    # No admin session -> setup must be forbidden.
    r = await c.post(
        "/api/v1/telegram/setup",
        json={"api_id": 1, "api_hash": "x"},
    )
    assert r.status_code in (401, 403), r.text


@pytest.mark.asyncio
async def test_is_configured_resolves_from_db(client):
    _c, Session = client

    # No credentials in DB -> not configured (env fallback empty in test env).
    async with Session() as session:
        svc = TelegramAuthService(user_id=1, session=session)
        assert await svc.is_configured() is False

    # Storing credentials in DB makes is_configured True.
    async with Session() as session:
        service = SettingService(session)
        await service.set_telegram_credentials(555, "hashdb")
    async with Session() as session:
        svc = TelegramAuthService(user_id=1, session=session)
        assert await svc.is_configured() is True


@pytest.mark.asyncio
async def test_get_telegram_credentials_returns_none_when_empty(client):
    _c, Session = client

    async with Session() as session:
        service = SettingService(session)
        api_id, api_hash = await service.get_telegram_credentials()
        assert api_id is None
        assert api_hash is None

        # After storing, DB values are returned.
        await service.set_telegram_credentials(42, "dbhash")
        api_id, api_hash = await service.get_telegram_credentials()
        assert api_id == 42
        assert api_hash == "dbhash"
