"""Regression tests for Phase 1 security hardening."""

from __future__ import annotations

import app.main as main_module
import pytest
from app.core.config import Settings, get_settings
from app.core.db import get_db
from app.core.media_policy import is_downloadable_mime, safe_disposition
from app.core.rate_limit import auth_rate_limiter
from app.core.security import hash_session_token
from app.main import _resolve_spa_candidate
from app.models import (  # noqa: F401
    Bookmark,
    Category,
    Channel,
    Media,
    Post,
    ReadingState,
    User,
    UserSession,
)
from app.models.base import Base
from app.models.user_session import UserSession as UserSessionModel
from app.services.telegram_service import TelegramAuthError, TelegramAuthService
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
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
    "sync_jobs",
    "audit_events",
]



# ---------------------------------------------------------------------------
# Config / CSP / SPA
# ---------------------------------------------------------------------------


def test_production_config_rejects_insecure_secret(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SECRET_KEY", "change-me-with-at-least-64-random-characters")
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(_env_file=None)


def test_config_rejects_wildcard_and_injection_origins():
    for bad in ("*", "https://a.example.com; script-src *", "https://a.example.com/path"):
        with pytest.raises(ValueError):
            Settings(_env_file=None, cors_origins=bad)


def test_spa_candidate_blocks_traversal_and_api(tmp_path):
    root = tmp_path / "dist"
    root.mkdir()
    (root / "index.html").write_text("ok", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")

    assert _resolve_spa_candidate(root, "../secret.txt") is None
    assert _resolve_spa_candidate(root, "api/v1/nope") is None
    assert _resolve_spa_candidate(root, "assets/../index.html") == (root / "index.html").resolve()


def test_csp_trusted_origin_is_unquoted(monkeypatch):
    from fastapi.testclient import TestClient

    s = get_settings()
    monkeypatch.setattr(s, "trusted_embed_origins", "https://enterprise.example.com")
    with TestClient(main_module.app) as client:
        r = client.get("/api/v1/health")
        csp = r.headers.get("content-security-policy", "")
        assert "frame-ancestors https://enterprise.example.com" in csp
        assert "frame-ancestors 'https://enterprise.example.com'" not in csp


# ---------------------------------------------------------------------------
# Media MIME policy
# ---------------------------------------------------------------------------


def test_media_policy_strict_allowlist_and_attachment():
    assert is_downloadable_mime("image/png")
    assert is_downloadable_mime("application/pdf")
    for bad in (
        "image/svg+xml",
        "text/html",
        "application/xhtml+xml",
        "application/javascript",
        "application/x-msdownload",
        "application/zip",
        "image/png; charset=utf-8",  # parameterized -> unknown/dangerous here
    ):
        if bad == "image/png; charset=utf-8":
            assert is_downloadable_mime(bad)  # normalized to image/png
        else:
            assert not is_downloadable_mime(bad), bad

    assert safe_disposition("image/png") == ("image/png", "inline")
    assert safe_disposition("application/pdf") == ("application/octet-stream", "attachment")
    assert safe_disposition("image/svg+xml") == ("application/octet-stream", "attachment")
    assert safe_disposition("text/html") == ("application/octet-stream", "attachment")


# ---------------------------------------------------------------------------
# Auth/API fixture
# ---------------------------------------------------------------------------


@pytest.fixture
async def client(tmp_path):
    auth_rate_limiter.clear()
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

    main_module.app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=main_module.app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c, Session
    main_module.app.dependency_overrides.clear()
    await engine.dispose()
    auth_rate_limiter.clear()


async def test_session_tokens_hashed_and_password_change_invalidates(client):
    c, Session = client
    r = await c.post(
        "/api/v1/auth/setup", json={"username": "admin", "password": "supersecret1"}
    )
    assert r.status_code == 201, r.text
    token = c.cookies.get("telegramfeed_session")
    assert token

    async with Session() as session:
        rows = (await session.execute(select(UserSessionModel))).scalars().all()
        assert len(rows) == 1
        assert rows[0].session_token != token
        assert rows[0].session_token == hash_session_token(token)

    # Password change requires current password and does not mutate on failure.
    r = await c.patch(
        "/api/v1/auth/me",
        json={"password": "newpassword1", "current_password": "wrong-password"},
    )
    assert r.status_code == 400

    # Previously this updated email before checking the current password.
    r = await c.patch(
        "/api/v1/auth/me",
        json={"email": "a@example.com", "password": "newpassword1", "current_password": "wrong"},
    )
    assert r.status_code == 400
    assert (await c.get("/api/v1/auth/me")).json()["email"] is None

    # Successful password change rotates the session token and invalidates the old one.
    old_token = token
    r = await c.patch(
        "/api/v1/auth/me",
        json={"password": "newpassword1", "current_password": "supersecret1"},
    )
    assert r.status_code == 200, r.text
    new_token = c.cookies.get("telegramfeed_session")
    assert new_token and new_token != old_token
    assert (await c.get("/api/v1/auth/me")).status_code == 200

    # Old token is no longer accepted even if explicitly supplied.
    c.cookies.clear()
    r = await c.get("/api/v1/auth/me", cookies={"telegramfeed_session": old_token})
    assert r.status_code == 401


async def test_login_rate_limited(client, monkeypatch):
    c, _ = client
    await c.post("/api/v1/auth/setup", json={"username": "admin", "password": "supersecret1"})
    await c.post("/api/v1/auth/logout")

    s = get_settings()
    monkeypatch.setattr(s, "auth_rate_limit_attempts", 2)
    for _ in range(2):
        r = await c.post(
            "/api/v1/auth/login", json={"username": "admin", "password": "wrong-pass"}
        )
        assert r.status_code == 401
    r = await c.post("/api/v1/auth/login", json={"username": "admin", "password": "wrong-pass"})
    assert r.status_code == 429
    assert "retry-after" in {k.lower() for k in r.headers}


async def test_categories_counts_patch_nulls_and_delete(client):
    c, Session = client
    await c.post("/api/v1/auth/setup", json={"username": "admin", "password": "supersecret1"})
    r = await c.post("/api/v1/categories", json={"name": "Tech", "slug": "tech"})
    cat_id = r.json()["id"]

    async with Session() as session:
        session.add(Channel(title="A", username="a", category_id=cat_id, source="web"))
        session.add(Channel(title="B", username="b", category_id=cat_id, source="web"))
        session.add(Channel(title="C", username="c", category_id=None, source="web"))
        await session.commit()

    r = await c.get("/api/v1/categories")
    assert r.json()[0]["channel_count"] == 2

    # Explicit null for required field rejected.
    r = await c.patch(f"/api/v1/categories/{cat_id}", json={"name": None})
    assert r.status_code == 422

    # Explicit null clears description.
    await c.patch(f"/api/v1/categories/{cat_id}", json={"description": "x"})
    r = await c.patch(f"/api/v1/categories/{cat_id}", json={"description": None})
    assert r.status_code == 200
    assert r.json()["description"] is None

    r = await c.delete(f"/api/v1/categories/{cat_id}")
    assert r.status_code == 204
    async with Session() as session:
        channels = (await session.execute(select(Channel))).scalars().all()
        assert all(ch.category_id is None for ch in channels)


async def test_feed_rejects_invalid_sort_and_date(client):
    c, _ = client
    await c.post("/api/v1/auth/setup", json={"username": "admin", "password": "supersecret1"})
    r = await c.get("/api/v1/feed", params={"sort": "password_hash"})
    assert r.status_code == 422
    r = await c.get("/api/v1/feed", params={"start_date": "not-a-date"})
    assert r.status_code == 422
    r = await c.get("/api/v1/search", params={"q": "!!!", "page": 1})
    assert r.status_code == 200
    assert r.json()["total"] == 0


async def test_send_code_does_not_log_out_authorized_session(monkeypatch):
    class FakeClient:
        def __init__(self, *args, **kwargs):
            self.logged_out = False
            self.disconnected = False

        async def connect(self):
            return None

        async def is_user_authorized(self):
            return True

        async def log_out(self):
            self.logged_out = True

        async def disconnect(self):
            self.disconnected = True

        def is_connected(self):
            return not self.disconnected

    created: list[FakeClient] = []

    def factory(*args, **kwargs):
        client = FakeClient()
        created.append(client)
        return client

    svc = TelegramAuthService(user_id=7)

    async def creds():
        return 12345, "hash"

    monkeypatch.setattr(svc, "_resolve_credentials", creds)
    monkeypatch.setattr("app.services.telegram_service.TelegramClient", factory)
    monkeypatch.setattr("app.services.telegram_service.settings.session_path", "/tmp")

    with pytest.raises(TelegramAuthError) as exc:
        await svc.send_code("+989123456789")
    assert exc.value.code == "already_authorized"
    assert created and not created[0].logged_out
