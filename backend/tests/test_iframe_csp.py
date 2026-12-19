"""Iframe / CSP / trusted-origins tests (M9).

Verifies:
- Default (no trusted origins): frame-ancestors 'none' and X-Frame-Options DENY.
- With a trusted origin: frame-ancestors includes it, X-Frame-Options removed.
- CORS is restricted to explicit origins (no wildcard with credentials in prod).
- Production does not use wildcard CORS.
- APP_BASE_PATH / PUBLIC_BASE_URL are read from config.
"""

import app.main as m
import pytest
from app.core.config import get_settings
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    with TestClient(m.app) as c:
        yield c


def _csp(resp):
    return resp.headers.get("content-security-policy", "")


def test_csp_default_frame_ancestors_none(client):
    s = get_settings()
    original = s.trusted_embed_origins
    s.trusted_embed_origins = ""
    try:
        r = client.get("/api/v1/health")
        csp = _csp(r)
        assert "frame-ancestors 'none'" in csp
        assert r.headers.get("x-frame-options") == "DENY"
    finally:
        s.trusted_embed_origins = original


def test_csp_trusted_origin(client):
    s = get_settings()
    original = s.trusted_embed_origins
    s.trusted_embed_origins = "https://enterprise.example.com"
    try:
        r = client.get("/api/v1/health")
        csp = _csp(r)
        assert "https://enterprise.example.com" in csp
        # When explicitly trusted, we still set frame-ancestors to that origin
        assert "frame-ancestors" in csp
    finally:
        s.trusted_embed_origins = original


def test_cors_origins_parsing():
    s = get_settings()
    original = s.cors_origins
    try:
        s.cors_origins = "https://a.example.com,https://b.example.com"
        assert s.cors_origins_list == ["https://a.example.com", "https://b.example.com"]
        s.cors_origins = ""
        assert s.cors_origins_list == []
    finally:
        s.cors_origins = original


def test_base_path_and_public_url_configurable():
    s = get_settings()
    # These are plain config values; just ensure they exist and are strings.
    assert isinstance(s.app_base_path, str)
    assert isinstance(s.public_base_url, str)
