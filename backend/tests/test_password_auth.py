"""Comprehensive regression tests for single-owner password auth, recovery, and sessions."""

from __future__ import annotations

import os
import secrets
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update

from app.core.config import get_settings
from app.core.database import get_engine, get_session_factory
from app.core.owner import _PH, digest
from app.main import app
from app.models import OwnerAuth, OwnerRecoveryCode, OwnerSession, Preference

CSRF = {"X-TiroKors": "1"}


@pytest.fixture
def auth_db(monkeypatch):
    url = os.getenv("TIRO_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Needs a dedicated migrated PostgreSQL test database")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("SESSION_SECRET", secrets.token_hex(32))
    bootstrap = secrets.token_urlsafe(24)
    monkeypatch.setenv("BOOTSTRAP_SECRET", bootstrap)
    monkeypatch.setenv("OWNER_TOKEN", "")
    get_settings.cache_clear()
    get_engine.cache_clear()

    with get_session_factory().begin() as db:
        db.execute(delete(OwnerSession))
        db.execute(delete(OwnerRecoveryCode))
        db.execute(delete(OwnerAuth))

    yield bootstrap

    with get_session_factory().begin() as db:
        db.execute(delete(OwnerSession))
        db.execute(delete(OwnerRecoveryCode))
        db.execute(delete(OwnerAuth))
    get_engine().dispose()
    get_engine.cache_clear()
    get_settings.cache_clear()


def _complete_setup(client: TestClient, bootstrap: str, password: str) -> list[str]:
    resp = client.post(
        "/api/v1/auth/setup",
        headers=CSRF,
        json={
            "bootstrap_secret": bootstrap,
            "password": password,
            "confirm_password": password,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["setup_pending_ack"] is True
    codes = body["recovery_codes"]
    assert len(codes) == 8

    # Acknowledgement required
    bad_ack = client.post(
        "/api/v1/auth/setup/acknowledge",
        headers=CSRF,
        json={"ack_token": body["ack_token"], "acknowledged": False},
    )
    assert bad_ack.status_code == 422

    ack = client.post(
        "/api/v1/auth/setup/acknowledge",
        headers=CSRF,
        json={"ack_token": body["ack_token"], "acknowledged": True, "remember_device": False},
    )
    assert ack.status_code == 200
    assert ack.json()["authenticated"] is True
    return codes


def test_first_time_setup_security_and_argon2id(auth_db):
    client = TestClient(app)

    status = client.get("/api/v1/auth/session")
    assert status.status_code == 200
    assert status.json()["authenticated"] is False
    assert status.json()["setup_required"] is True

    # Unauthorized setup rejected
    assert (
        client.post(
            "/api/v1/auth/setup",
            headers=CSRF,
            json={
                "bootstrap_secret": "wrong-bootstrap-secret",
                "password": "correct horse battery staple",
                "confirm_password": "correct horse battery staple",
            },
        ).status_code
        == 401
    )

    # Weak/short password rejected
    assert (
        client.post(
            "/api/v1/auth/setup",
            headers=CSRF,
            json={
                "bootstrap_secret": auth_db,
                "password": "short",
                "confirm_password": "short",
            },
        ).status_code
        == 422
    )

    # Support >= 64-char passphrase
    long_passphrase = " ".join(["correct-horse-battery-staple"] * 3)
    assert len(long_passphrase) >= 64

    codes = _complete_setup(client, auth_db, long_passphrase)

    # Argon2id hash & no plaintext persistence
    with get_session_factory()() as db:
        auth_row = db.get(OwnerAuth, 1)
        assert auth_row is not None
        assert auth_row.setup_completed is True
        assert auth_row.password_hash.startswith("$argon2id$")
        assert long_passphrase not in auth_row.password_hash
        assert _PH.verify(auth_row.password_hash, long_passphrase)
        stored_codes = db.scalars(select(OwnerRecoveryCode.code_digest)).all()
        assert len(stored_codes) == 8
        for code in codes:
            assert code not in stored_codes

    # Concurrent / repeat setup permanently disabled
    assert (
        client.post(
            "/api/v1/auth/setup",
            headers=CSRF,
            json={
                "bootstrap_secret": auth_db,
                "password": long_passphrase,
                "confirm_password": long_passphrase,
            },
        ).status_code
        == 409
    )


def test_login_cooldown_remember_device_and_session_rotation(auth_db):
    client = TestClient(app)
    pw = "alpha-bravo-charlie-delta-1234"
    _complete_setup(client, auth_db, pw)
    assert client.post("/api/v1/auth/logout", headers=CSRF).status_code == 200

    # Legacy Bearer login is disabled
    assert (
        client.post(
            "/api/v1/auth/login",
            headers={**CSRF, "Authorization": "Bearer " + auth_db},
        ).status_code
        == 401
    )

    # Trigger progressive cooldown after 5 wrong attempts
    for _ in range(5):
        r = client.post("/api/v1/auth/login", headers=CSRF, json={"password": "wrong-password-123"})
        assert r.status_code == 401
        assert "Invalid" in r.json()["detail"]

    throttled = client.post("/api/v1/auth/login", headers=CSRF, json={"password": pw})
    assert throttled.status_code == 429
    assert "Retry-After" in throttled.headers

    # Clear cooldown to test valid login + remember_device + rotation
    with get_session_factory().begin() as db:
        db.execute(
            update(OwnerAuth).values(
                failed_attempts=0, cooldown_until=datetime.now(UTC) - timedelta(seconds=1)
            )
        )

    login1 = client.post(
        "/api/v1/auth/login",
        headers=CSRF,
        json={"password": pw, "remember_device": False},
    )
    assert login1.status_code == 200
    assert "HttpOnly" in login1.headers["set-cookie"]
    sid1 = login1.json()["session_id"]

    # Remember-device extends TTL to 30 days and rotates session ID
    login2 = client.post(
        "/api/v1/auth/login",
        headers=CSRF,
        json={"password": pw, "remember_device": True},
    )
    assert login2.status_code == 200
    sid2 = login2.json()["session_id"]
    assert sid2 != sid1
    assert "Max-Age=2592000" in login2.headers["set-cookie"]


def test_password_change_recovery_and_session_revocation(auth_db):
    client_a = TestClient(app)
    client_b = TestClient(app)
    pw1 = "first-strong-passphrase-2026"
    pw2 = "second-strong-passphrase-2026"
    pw3 = "third-strong-passphrase-2026"
    codes = _complete_setup(client_a, auth_db, pw1)

    # Second device logs in
    assert client_b.post("/api/v1/auth/login", headers=CSRF, json={"password": pw1}).status_code == 200

    sessions_resp = client_a.get("/api/v1/auth/sessions")
    assert sessions_resp.status_code == 200
    sessions = sessions_resp.json()["sessions"]
    assert len(sessions) == 2
    other_id = next(s["id"] for s in sessions if not s["is_current"])

    # Cannot delete current session via DELETE endpoint
    current_id = next(s["id"] for s in sessions if s["is_current"])
    assert client_a.delete(f"/api/v1/auth/sessions/{current_id}", headers=CSRF).status_code == 400

    # Revoke other session
    assert client_a.delete(f"/api/v1/auth/sessions/{other_id}", headers=CSRF).status_code == 200
    assert client_b.get("/api/v1/preferences").status_code == 401

    # Re-login B, then change password on A -> B must be revoked and old password rejected
    assert client_b.post("/api/v1/auth/login", headers=CSRF, json={"password": pw1}).status_code == 200
    assert (
        client_a.post(
            "/api/v1/auth/password/change",
            headers=CSRF,
            json={"current_password": "wrong", "new_password": pw2, "confirm_password": pw2},
        ).status_code
        == 401
    )
    assert (
        client_a.post(
            "/api/v1/auth/password/change",
            headers=CSRF,
            json={"current_password": pw1, "new_password": pw2, "confirm_password": pw2},
        ).status_code
        == 200
    )
    assert client_b.get("/api/v1/preferences").status_code == 401
    assert client_a.get("/api/v1/preferences").status_code == 200
    assert client_b.post("/api/v1/auth/login", headers=CSRF, json={"password": pw1}).status_code == 401

    # Redeem single-use recovery code
    client_c = TestClient(app)
    redeem = client_c.post(
        "/api/v1/auth/recovery/redeem",
        headers=CSRF,
        json={"recovery_code": codes[0], "new_password": pw3, "confirm_password": pw3},
    )
    assert redeem.status_code == 200
    assert redeem.json()["remaining_recovery_codes"] == 7
    assert client_a.get("/api/v1/preferences").status_code == 401  # old session revoked

    # Reuse of same recovery code rejected
    assert (
        client_c.post(
            "/api/v1/auth/recovery/redeem",
            headers=CSRF,
            json={"recovery_code": codes[0], "new_password": pw1, "confirm_password": pw1},
        ).status_code
        == 401
    )

    # Regenerate codes requires current password
    regen = client_c.post(
        "/api/v1/auth/recovery/regenerate",
        headers=CSRF,
        json={"current_password": pw3},
    )
    assert regen.status_code == 200
    new_codes = regen.json()["recovery_codes"]
    assert len(new_codes) == 8 and new_codes[0] != codes[1]

    # Sign out of all devices requires current password
    assert (
        client_c.post(
            "/api/v1/auth/sessions/revoke-all",
            headers=CSRF,
            json={"current_password": pw3},
        ).status_code
        == 200
    )
    assert client_c.get("/api/v1/preferences").status_code == 401


def test_expired_session_rejected_and_legacy_owner_token_migration(monkeypatch):
    url = os.getenv("TIRO_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Needs a dedicated migrated PostgreSQL test database")
    legacy_token = secrets.token_hex(32)
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("OWNER_TOKEN", legacy_token)
    monkeypatch.setenv("SESSION_SECRET", "")
    monkeypatch.setenv("BOOTSTRAP_SECRET", "")
    get_settings.cache_clear()
    get_engine.cache_clear()

    with get_session_factory().begin() as db:
        db.execute(delete(OwnerSession))
        db.execute(delete(OwnerRecoveryCode))
        db.execute(delete(OwnerAuth))
        db.merge(Preference(id=1, settings={"ai_provider": "gemini"}))

    try:
        client = TestClient(app)
        status = client.get("/api/v1/auth/session").json()
        assert status["setup_required"] is True
        assert status["migration_from_token"] is True

        prior_digest = digest(secrets.token_hex(32))
        with get_session_factory().begin() as db:
            db.add(OwnerSession(digest=prior_digest, expires_at=datetime.now(UTC) + timedelta(hours=1)))

        # Migrate using OWNER_TOKEN as proof of ownership
        _complete_setup(client, legacy_token, "test-migrated-owner-pass")
        assert client.get("/api/v1/preferences").json()["ai_provider"] == "gemini"

        with get_session_factory().begin() as db:
            assert db.get(OwnerSession, prior_digest) is None

        # Legacy Bearer login remains disabled even if OWNER_TOKEN still set in env
        assert (
            client.post(
                "/api/v1/auth/login",
                headers={**CSRF, "Authorization": "Bearer " + legacy_token},
            ).status_code
            == 401
        )

        # Expire current session in DB and verify rejection
        cookie_val = client.cookies.get("tk_session")
        with get_session_factory().begin() as db:
            db.execute(
                update(OwnerSession)
                .where(OwnerSession.digest == digest(cookie_val))
                .values(expires_at=datetime.now(UTC) - timedelta(minutes=5))
            )
        assert client.get("/api/v1/preferences").status_code == 401
    finally:
        with get_session_factory().begin() as db:
            db.execute(delete(OwnerSession))
            db.execute(delete(OwnerRecoveryCode))
            db.execute(delete(OwnerAuth))
        get_engine().dispose()
        get_engine.cache_clear()
        get_settings.cache_clear()

def test_security_actions_share_login_cooldown(auth_db):
    client = TestClient(app)
    password = secrets.token_hex(24)
    _complete_setup(client, auth_db, password)
    for action in ["recovery/regenerate", "sessions/revoke-all"] * 2 + ["password/change"]:
        payload = {"current_password": "incorrect-password"}
        if action == "password/change":
            new = secrets.token_hex(24)
            payload.update(new_password=new, confirm_password=new)
        assert client.post(f"/api/v1/auth/{action}", headers=CSRF, json=payload).status_code == 401
    response = client.post("/api/v1/auth/login", headers=CSRF, json={"password": password})
    assert response.status_code == 429


@pytest.mark.parametrize(
    ("endpoint", "field"),
    [("login", "password"), ("setup", "bootstrap_secret"), ("recovery/redeem", "recovery_code")],
)
def test_validation_errors_never_echo_secrets(endpoint, field):
    secret = secrets.token_hex(150)
    response = TestClient(app).post(
        f"/api/v1/auth/{endpoint}", headers=CSRF, json={field: secret}
    )
    assert response.status_code == 422
    assert secret not in response.text
    assert response.headers["cache-control"] == "no-store"


def test_resume_setup_requires_original_secrets_and_replaces_pending_codes(auth_db):
    client = TestClient(app)
    password = "మేఘం café 🌙 " + secrets.token_hex(10)

    def start(secret, pw, confirm=None):
        return client.post(
            "/api/v1/auth/setup",
            headers=CSRF,
            json={"bootstrap_secret": secret, "password": pw, "confirm_password": confirm or pw},
        )

    assert start(auth_db, password, password + "x").status_code == 422
    first = start(auth_db, password).json()
    assert client.get("/api/v1/auth/session").json()["setup_pending_ack"]
    assert start("wrong-secret", password).status_code == 401
    assert start(auth_db, password + "x").status_code == 401
    assert client.get("/api/v1/preferences").status_code == 401
    second = start(auth_db, password).json()
    assert set(first["recovery_codes"]).isdisjoint(second["recovery_codes"])
    for batch, expected in ((first, 401), (second, 200)):
        assert client.post(
            "/api/v1/auth/setup/acknowledge",
            headers=CSRF,
            json={"ack_token": batch["ack_token"], "acknowledged": True},
        ).status_code == expected
    assert start(auth_db, password).status_code == 409
    with get_session_factory()() as db:
        assert set(db.scalars(select(OwnerRecoveryCode.code_digest))) == {
            digest(code) for code in second["recovery_codes"]
        }
    assert client.post("/api/v1/auth/logout", headers=CSRF).status_code == 200
    assert client.post("/api/v1/auth/login", headers=CSRF, json={"password": password}).status_code == 200
