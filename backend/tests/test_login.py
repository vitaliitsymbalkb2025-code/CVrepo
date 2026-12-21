import time

import pytest

from app import security
from app.config import settings
from app.routers import auth


@pytest.fixture(autouse=True)
def _login_settings(monkeypatch):
    monkeypatch.setattr(settings, "admin_password", "correct-horse-battery")
    monkeypatch.setattr(settings, "api_secret_key", "test-signing-key-0123456789")
    auth._fails.clear()


def login(anon, pw="correct-horse-battery"):
    return anon.post("/auth/login", json={"password": pw})


def test_login_returns_token_that_opens_the_api(anon):
    r = login(anon)
    assert r.status_code == 200
    token = r.json()["token"]
    assert anon.get("/products").status_code == 401
    assert anon.get("/products", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert anon.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).json() == {"user": "admin"}


def test_wrong_password_rejected_and_audited(anon, client):
    assert login(anon, "nope").status_code == 401
    actions = [a["action"] for a in client.get("/audit-log").json()]
    assert "auth.login_failed" in actions


def test_brute_force_is_throttled(anon):
    for _ in range(auth.MAX_FAILS):
        assert login(anon, "nope").status_code == 401
    assert login(anon, "nope").status_code == 429
    assert login(anon).status_code == 429  # even the right password waits


def test_login_disabled_without_password(anon, monkeypatch):
    monkeypatch.setattr(settings, "admin_password", "")
    assert login(anon, "anything").status_code == 401


def test_tampered_and_expired_tokens_rejected(anon):
    token, _ = security.issue_token()
    body, sig = token.split(".")
    assert not security.verify_token(f"{body}.{sig[:-2]}xx")
    assert not security.verify_token("garbage")
    old, _ = security.issue_token(now=time.time() - settings.session_ttl_seconds - 10)
    assert not security.verify_token(old)
    assert anon.get("/products", headers={"Authorization": f"Bearer {old}"}).status_code == 401


def test_token_invalid_without_signing_key(monkeypatch):
    token, _ = security.issue_token()
    monkeypatch.setattr(settings, "api_secret_key", "")
    assert not security.verify_token(token)


def test_login_refuses_weak_signing_key(anon, monkeypatch):
    monkeypatch.setattr(settings, "api_secret_key", "change-me")
    assert login(anon).status_code == 503
