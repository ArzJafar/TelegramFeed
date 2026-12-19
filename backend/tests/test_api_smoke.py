"""API smoke tests (no DB required): health, auth guard, security headers."""

import app.main as m
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    with TestClient(m.app) as c:
        yield c


def test_health_ok(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_auth_me_requires_session(client):
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 401


def test_security_headers_present(client):
    r = client.get("/api/v1/health")
    assert "content-security-policy" in {k.lower() for k in r.headers}
    csp = r.headers.get("content-security-policy", "")
    assert "frame-ancestors" in csp
    assert r.headers.get("x-content-type-options") == "nosniff"


def test_protected_channel_requires_admin(client):
    r = client.post("/api/v1/channels", json={"username": "@x"})
    assert r.status_code == 401


def test_unknown_route_404(client):
    r = client.get("/api/v1/does-not-exist")
    assert r.status_code == 404
