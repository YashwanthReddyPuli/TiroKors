import os
import secrets
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import update

from app.api.v1.core import Preferences
from app.core.config import get_settings
from app.core.database import get_engine, get_session_factory
from app.core.queue import claim, enqueue, transition
from app.main import app
from app.models import Task


@pytest.mark.parametrize(
    "bad",
    [
        {"stipend_min_inr": -1},
        {"api_key": "secret"},
        {"roles": [" "]},
        {"notifications": {"email": "yes"}},
        {"discovery_frequency_hours": 0},
    ],
)
def test_validation(bad):
    with pytest.raises(ValidationError):
        Preferences.model_validate(bad)


@pytest.fixture
def database(monkeypatch):
    url = os.getenv("TIRO_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Needs a dedicated migrated PostgreSQL test database")
    monkeypatch.setenv("DATABASE_URL", url)
    token = secrets.token_urlsafe(32)
    monkeypatch.setenv("OWNER_TOKEN", token)
    get_settings.cache_clear()
    get_engine.cache_clear()
    yield token
    get_engine().dispose()
    get_engine.cache_clear()
    get_settings.cache_clear()


def test_owner(database):
    client = TestClient(app)
    endpoint = "/api/v1/preferences"
    headers = {"X-TiroKors": "1"}
    assert client.get(endpoint).status_code == 401
    assert (
        client.post("/api/v1/auth/login", headers={"Authorization": "Bearer invalid"}).status_code
        == 401
    )
    response = client.post("/api/v1/auth/login", headers={"Authorization": "Bearer " + database})
    assert response.status_code == 200 and "HttpOnly" in response.headers["set-cookie"]
    cookie = client.cookies.get("tk_session")
    assert client.patch(endpoint, json={}).status_code == 403
    assert (
        client.patch(
            endpoint,
            headers=headers,
            json={"roles": ["Agentic AI"], "notifications": {"email": True}},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            endpoint, headers=headers, json={"notifications": {"telegram": True}}
        ).status_code
        == 200
    )
    assert client.patch(endpoint, headers=headers, json={"unknown": True}).status_code == 422
    saved = client.get(endpoint).json()
    assert saved["roles"] == ["Agentic AI"]
    assert saved["notifications"]["email"] and saved["notifications"]["telegram"]
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 200
    assert client.get(endpoint, headers={"cookie": "tk_session=" + cookie}).status_code == 401


def test_queue(database):
    factory = get_session_factory()
    key = secrets.token_hex(16)
    with factory.begin() as db:
        uid = enqueue(db, key, key, {})
        assert uid == enqueue(db, key, key, {})
        with pytest.raises(ValueError):
            enqueue(db, key, key, {"different": 1})
    with factory.begin() as db:
        assert claim(db, [key]).id == uid
        with factory.begin() as other:
            assert claim(other, [key]) is None
    with factory.begin() as db:
        assert transition(db, uid, 1, "heartbeat")
        db.execute(
            update(Task)
            .where(Task.id == uid)
            .values(lease_until=datetime.now(UTC) - timedelta(hours=1))
        )
    with factory.begin() as db:
        assert claim(db, [key]).attempts == 2
        assert not transition(db, uid, 1, "success")
        assert transition(db, uid, 2, "failure")
    with factory.begin() as db:
        assert claim(db, [key]) is None
        db.execute(
            update(Task)
            .where(Task.id == uid)
            .values(run_after=datetime.now(UTC) - timedelta(hours=1))
        )
        assert claim(db, [key]).attempts == 3
        assert transition(db, uid, 3, "failure")
    with factory.begin() as db:
        assert db.get(Task, uid).status == "failed"


def test_handler_dispatch(database):
    from app.core.queue import run_once

    factory = get_session_factory()
    kind = secrets.token_hex(12)
    with factory.begin() as db:
        uid = enqueue(db, kind, kind, {"board": "test"})

    def handle(payload, heartbeat):
        assert payload == {"board": "test"}
        assert heartbeat()

    assert run_once({kind: handle}, factory)
    assert not run_once({kind: handle}, factory)
    with factory.begin() as db:
        assert db.get(Task, uid).status == "completed"


def test_private_inbox():
    client = TestClient(app)
    for method, path in [
        ("GET", "opportunities"),
        ("POST", "opportunities/import"),
        ("PATCH", "opportunities/1/lifecycle"),
        ("GET", "sources"),
        ("POST", "discovery/runs"),
    ]:
        assert (
            client.request(method, "/api/v1/" + path, headers={"X-TiroKors": "1"}).status_code
            == 401
        )


def test_discovery_flow(database, monkeypatch):
    from app.core.queue import run_once
    from app.discovery import worker
    from app.discovery.service import DiscoveryService

    client = TestClient(app, base_url="http://testserver/api/v1/", headers={"X-TiroKors": "1"})
    assert (
        client.post("auth/login", headers={"Authorization": "Bearer " + database}).status_code
        == 200
    )
    company = "Synthetic " + secrets.token_hex(8)
    payload = dict(
        title="Data Science Intern",
        company=company,
        location="Mumbai, India",
        stipend_min=20000,
        work_mode="hybrid",
    )
    uid = client.post("opportunities/import", json=payload).json()["id"]
    assert (
        client.patch(f"opportunities/{uid}/lifecycle", json={"status": "saved"}).status_code == 200
    )
    assert client.post("opportunities/import", json=payload).json()["id"] == uid
    rows = client.get("opportunities", params={"q": company, "status": "saved"}).json()["items"]
    assert len(rows) == 1 and rows[0]["stipend_min"] == 20000 and rows[0]["work_mode"] == "hybrid"
    monkeypatch.setattr(worker, "DiscoveryService", lambda: DiscoveryService(catalog=[]))
    task = client.post("discovery/runs").json()["task_id"]
    assert client.post("discovery/runs").json()["task_id"] == task
    assert run_once({"discovery": worker.discover}, get_session_factory())
    result = client.get(f"tasks/{task}").json()
    assert result["status"] == "completed" and result["summary"]["sources_checked"] == 0
    assert client.get("sources").json()["last_run"] == result["summary"]


def test_resume_flow(database):
    from io import BytesIO

    from docx import Document

    from app.core.queue import run_once
    from app.matching import match_resume

    client = TestClient(app, base_url="http://testserver/api/v1/", headers={"X-TiroKors": "1"})
    assert (
        client.post("auth/login", headers={"Authorization": "Bearer " + database}).status_code
        == 200
    )
    assert client.post("resumes", files={"file": ("bad.pdf", b"bad")}).status_code == 422
    ids = []
    for skill in ["Python", "PyTorch"]:
        doc = Document()
        doc.add_paragraph("Synthetic test resume with " + skill + " project")
        buf = BytesIO()
        doc.save(buf)
        files = {"file": ("sample.docx", buf.getvalue())}
        row = client.post("resumes", files=files).json()
        assert row["skills"] == [skill]
        ids.append(row["id"])
        assert client.post("resumes", files=files).json()["id"] == row["id"]
    assert len(set(ids)) == 2
    assert "Synthetic test resume" not in client.get("resumes").text
    opp = client.post(
        "opportunities/import",
        json=dict(
            title="Data Science Intern",
            company="Synthetic " + secrets.token_hex(8),
            location="India",
            description="Python and SQL",
        ),
    ).json()
    task = client.post("opportunities/" + opp["id"] + "/match", json={"resume_id": ids[0]}).json()[
        "task_id"
    ]
    assert run_once({"match": match_resume}, get_session_factory())
    result = client.get("tasks/" + task).json()["summary"]
    assert result["matched"] == ["Python"] and result["missing"] == ["SQL"]
    assert client.delete("resumes/" + ids[0]).status_code == 200
    assert client.get("tasks/" + task).status_code == 404
    assert ids[1] in client.get("resumes").text
