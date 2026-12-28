"""Defensive privacy, auth, upload, redaction, and configuration regression tests."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.exc import OperationalError

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.api.v1 import health as health_module
from app.api.v1.core import Preferences
from app.core.config import Settings
from app.discovery.base import redact_sensitive
from app.discovery.registry import INVESTIGATED_PORTAL_CATALOG
from app.main import app

client = TestClient(app)


def test_protected_routes_require_owner_auth_and_csrf_header():
    for path in (
        "/api/v1/opportunities",
        "/api/v1/sources",
        "/api/v1/preferences",
        "/api/v1/resumes",
        "/api/v1/applications",
        "/api/v1/analytics",
    ):
        resp = client.get(path)
        assert resp.status_code == 401, f"Expected 401 on {path}, got {resp.status_code}"

    # Mutating routes without X-TiroKors header must be rejected (403)
    for path in ("/api/v1/opportunities/import", "/api/v1/applications", "/api/v1/auth/logout"):
        resp = client.post(path, json={})
        assert resp.status_code == 403, f"Expected 403 without CSRF header on {path}"


def test_short_owner_token_rejected_without_leaking_secret(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://qa:qa@localhost:5432/qa")
    monkeypatch.setenv("SESSION_SECRET", "")
    monkeypatch.setenv("OWNER_TOKEN", "short-token")
    from app.core import config as cfg

    cfg.get_settings.cache_clear()
    try:
        resp = client.post(
            "/api/v1/auth/login",
            headers={"X-TiroKors": "1"},
            json={"password": "synthetic-password-123"},
        )
        assert resp.status_code == 503
        assert "short-token" not in resp.text
    finally:
        cfg.get_settings.cache_clear()


def test_database_offline_error_redacts_internal_details(monkeypatch):
    def fail():
        raise OperationalError("SELECT 1", {}, RuntimeError("secret-db-password-leak"))

    monkeypatch.setattr(health_module, "ping_database", fail)
    resp = client.get("/api/v1/ready")
    assert resp.status_code == 503
    assert resp.json() == {"status": "not_ready", "database": "unavailable"}
    assert "secret-db-password-leak" not in resp.text


def test_settings_and_logs_redact_credentials():
    settings = Settings(
        database_url=SecretStr("postgresql+psycopg://owner:synthetic-pass-123@db:5432/tirokors"),
        owner_token=SecretStr("synthetic-owner-token-at-least-32-chars"),
    )
    assert "synthetic-pass-123" not in repr(settings)
    assert "synthetic-owner-token" not in repr(settings)

    redacted = redact_sensitive("error calling api_key=tok_xyz authorization=Bearer_abc")
    assert "tok_xyz" not in redacted
    assert "Bearer_abc" not in redacted


def test_preferences_default_to_opt_in_notifications_and_local_ai():
    prefs = Preferences()
    assert prefs.notifications.telegram is False
    assert prefs.notifications.email is False
    assert prefs.ai_provider == "ollama"


def test_unsupported_external_portals_remain_disabled():
    for cap in INVESTIGATED_PORTAL_CATALOG:
        if cap.policy_status == "unsupported":
            assert cap.enabled is False


def test_frontend_never_stores_secrets_in_browser_storage():
    frontend_src = REPO_ROOT / "frontend" / "src"
    for ts_file in frontend_src.rglob("*.ts*"):
        text = ts_file.read_text(encoding="utf-8")
        for match in re.finditer(r"(localStorage|sessionStorage)\.(setItem|getItem)\(([^)]+)\)", text):
            key_arg = match.group(3).lower()
            assert "token" not in key_arg and "secret" not in key_arg and "password" not in key_arg, (
                f"Potential client-side secret storage in {ts_file}: {match.group(0)}"
            )


def test_owner_cookie_attributes_enforced_in_source():
    owner_py = (BACKEND_ROOT / "app" / "core" / "owner.py").read_text(encoding="utf-8")
    assert "httponly=True" in owner_py
    assert 'samesite="strict"' in owner_py
    assert 'path="/api"' in owner_py
    assert "hmac.digest(" in owner_py
