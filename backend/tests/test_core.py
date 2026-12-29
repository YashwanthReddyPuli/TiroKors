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
from app.models import OwnerAuth, OwnerRecoveryCode, OwnerSession, Task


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
    monkeypatch.setenv("SESSION_SECRET", token)
    monkeypatch.setenv("BOOTSTRAP_SECRET", token)
    monkeypatch.setenv("OWNER_TOKEN", "")
    get_settings.cache_clear()
    get_engine.cache_clear()
    with get_session_factory().begin() as db:
        from sqlalchemy import delete

        db.execute(delete(OwnerSession))
        db.execute(delete(OwnerRecoveryCode))
        db.execute(delete(OwnerAuth))
    yield token
    with get_session_factory().begin() as db:
        from sqlalchemy import delete

        db.execute(delete(OwnerSession))
        db.execute(delete(OwnerRecoveryCode))
        db.execute(delete(OwnerAuth))
    get_engine().dispose()
    get_engine.cache_clear()
    get_settings.cache_clear()


def _setup_and_login(
    client: TestClient, bootstrap: str, password: str = "synthetic-owner-pass-2026"
):
    prefix = "" if str(client.base_url).endswith("/api/v1/") else "/api/v1/"
    headers = {"X-TiroKors": "1"}
    setup = client.post(
        prefix + "auth/setup",
        headers=headers,
        json={"bootstrap_secret": bootstrap, "password": password, "confirm_password": password},
    )
    assert setup.status_code == 200
    ack = client.post(
        prefix + "auth/setup/acknowledge",
        headers=headers,
        json={"ack_token": setup.json()["ack_token"], "acknowledged": True},
    )
    assert ack.status_code == 200
    return client.post(prefix + "auth/login", headers=headers, json={"password": password})


def test_owner(database):
    client = TestClient(app)
    endpoint = "/api/v1/preferences"
    headers = {"X-TiroKors": "1"}
    assert client.get(endpoint).status_code == 401
    assert (
        client.post(
            "/api/v1/auth/login", headers=headers, json={"password": "invalid-password-123"}
        ).status_code
        == 403
    )
    response = _setup_and_login(client, database)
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
    assert client.patch(
        endpoint, headers=headers, json={"academic_profile": {"degree": "B.Tech", "semester": 5}}
    ).is_success
    assert client.patch(
        endpoint, headers=headers, json={"academic_profile": {"branch": "CSE"}}
    ).is_success
    profile = client.get(endpoint).json()["academic_profile"]
    assert profile["degree"] == "B.Tech" and profile["branch"] == "CSE" and profile["semester"] == 5
    assert (
        client.patch(endpoint, headers=headers, json={"academic_profile": {"cgpa": 11}}).status_code
        == 422
    )
    schedule = {"quiet_start": 23, "quiet_end": 8, "digest_hour": 0}
    assert (
        client.patch(endpoint, headers=headers, json={"notifications": schedule}).status_code == 200
    )
    assert (
        client.patch(
            endpoint, headers=headers, json={"notifications": {"quiet_end": 24}}
        ).status_code
        == 422
    )
    saved = client.get(endpoint).json()
    assert schedule.items() <= saved["notifications"].items()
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
    assert _setup_and_login(client, database).status_code == 200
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
    from uuid import UUID
    with get_session_factory()() as db:
        assert db.get(Task, UUID(task)).payload["full_sync"] is True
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
    assert _setup_and_login(client, database).status_code == 200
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
    comparison = client.get("opportunities/" + opp["id"] + "/resume-ranking")
    assert comparison.status_code == 200
    assert "Synthetic test resume" not in comparison.text
    assert [(r["id"], r["score"]) for r in comparison.json()] == [(ids[0], 50), (ids[1], 0)]
    assert all(r["ai"] == "off" for r in comparison.json())
    task = client.post("opportunities/" + opp["id"] + "/match", json={"resume_id": ids[0]}).json()[
        "task_id"
    ]
    assert run_once({"match": match_resume}, get_session_factory())
    result = client.get("tasks/" + task).json()["summary"]
    assert result["matched"] == ["Python"] and result["missing"] == ["SQL"]
    assert client.delete("resumes/" + ids[0]).status_code == 200
    assert client.get("tasks/" + task).status_code == 404
    assert ids[1] in client.get("resumes").text


def test_application_lifecycle(database):
    from app.models import Resume

    client = TestClient(app, base_url="http://testserver/api/v1/", headers={"X-TiroKors": "1"})
    assert client.get("applications").status_code == 401
    assert _setup_and_login(client, database).status_code == 200
    with get_session_factory().begin() as db:
        resume = Resume(
            name="Synthetic.pdf", digest=secrets.token_hex(32), content="Synthetic resume"
        )
        db.add(resume)
    opp = client.post(
        "opportunities/import",
        json=dict(
            title="Data Science Intern",
            company="Synthetic " + secrets.token_hex(8),
            location="India",
        ),
    ).json()
    draft = dict(
        resume_id=str(resume.id),
        opportunity_id=opp["id"],
        destination="https://example.invalid/apply",
        cover_letter="Test",
    )
    first = client.post("applications", json=draft).json()
    assert client.post("applications", json=draft).status_code == 409
    path = "applications/" + first["id"]

    def version(item):
        return dict(revision=item["revision"], payload_hash=item["draftPayload"]["payloadHash"])

    assert client.patch(path, json=dict(revision=1, status="applied")).status_code == 409
    assert (
        client.post(path + "/confirm", json=version(first) | {"outcome": "applied"}).status_code
        == 409
    )
    assert (
        client.post(path + "/approve", json=dict(revision=1, payload_hash="0" * 64)).status_code
        == 409
    )
    approved = client.post(path + "/approve", json=version(first)).json()
    assert approved["status"] == "approved"
    assert client.post(path + "/approve", json=version(first)).status_code == 409
    edited = client.post(
        "applications", json=draft | dict(revision=2, cover_letter="New draft")
    ).json()
    assert not edited["approvalState"]["approved"]
    assert (
        client.post(path + "/confirm", json=version(approved) | {"outcome": "applied"}).status_code
        == 409
    )
    lifecycle = "opportunities/" + opp["id"] + "/lifecycle"
    assert client.patch(lifecycle, json={"status": "expired"}).status_code == 200
    assert client.post(path + "/approve", json=version(edited)).status_code == 409
    assert client.patch(lifecycle, json={"status": "saved"}).status_code == 200
    approved = client.post(path + "/approve", json=version(edited)).json()
    payload = version(approved) | {"outcome": "needs_review"}
    assert client.post(path + "/confirm", json=payload).json()["status"] == "needs_review"
    assert client.post(path + "/confirm", json=payload).status_code == 409
    resolve = dict(revision=5, status="applied")
    assert client.patch(path, json=resolve).status_code == 409
    assert client.patch(path, json=resolve | {"note": "Verified receipt"}).status_code == 200
    meeting = dict(
        revision=6,
        status="interview",
        interview_at="2099-01-02T14:00:00+05:30",
        follow_up_at="2020-01-01T10:00:00+05:30",
    )
    assert client.patch(path, json=meeting).status_code == 200
    assert opp["id"] in {r["id"] for r in client.get("opportunities").json()["items"]}
    assert opp["id"] not in {
        r["id"] for r in client.get("opportunities?hide_applied=true").json()["items"]
    }
    stats = client.get("analytics").json()
    assert first["id"] in stats["upcoming"] and first["id"] in stats["due"]
    assert stats["summary"]["interview_conversion_rate"] > 0
    assert client.patch(path, json=dict(revision=7, status="offer")).json()["followUpDueAt"] is None
    assert [e["revision"] for e in client.get(path + "/history").json()] == list(range(8, 0, -1))


def test_encrypted_storage_and_one_time_delivery(database, monkeypatch):
    import asyncio

    from cryptography.fernet import Fernet
    from pydantic import SecretStr

    from app.communications import dispatch
    from app.communications.gmail.oauth import GMAIL_READONLY_SCOPE, OAuthTokenBundle
    from app.communications.live import EncryptedStore, notice
    from app.communications.notifications.schemas import DeliveryReceipt
    from app.models import MailConnection

    monkeypatch.setenv("GMAIL_ENCRYPTION_KEY", Fernet.generate_key().decode())
    store = EncryptedStore()
    token = secrets.token_urlsafe()
    store.save_tokens(
        "owner",
        OAuthTokenBundle(
            account_id="owner",
            access_token=SecretStr(token),
            expires_at=datetime.now(UTC) + timedelta(hours=1),
            scopes=[GMAIL_READONLY_SCOPE],
        ),
    )
    with get_session_factory().begin() as db:
        assert token not in db.get(MailConnection, 1).encrypted
        notice(db, "test-only", "Synthetic")
    assert store.load_tokens("owner").access_token.get_secret_value() == token
    store.delete_tokens("owner")
    assert store.load_tokens("owner") is None
    sent = []

    class Fake:
        connected = True

        async def send_event(self, event):
            sent.append(event.body)
            return DeliveryReceipt(
                channel="telegram", idempotency_key=event.idempotency_key, status="delivered"
            )

    from app.api.v1.core import Preferences

    monkeypatch.setattr(
        dispatch,
        "read_preferences",
        lambda: Preferences(notifications={"telegram": True, "digest": False}),
    )
    monkeypatch.setattr(dispatch, "adapters", lambda: {"telegram": Fake()})
    monkeypatch.setattr(dispatch, "is_in_quiet_hours", lambda *_: False)
    for _ in range(2):
        asyncio.run(dispatch.deliver(datetime.now(UTC)))
    assert len(sent) == 1 and "Synthetic" not in sent[0]


def test_worker_check_in_is_private_and_expires(database, monkeypatch, tmp_path):
    from app.core.worker_status import check_in
    from app.models import WorkerStatus

    client = TestClient(app)
    url = "/api/v1/notifications"
    assert client.get(url).status_code == 401
    _setup_and_login(client, database)
    marker = secrets.token_hex(20)
    for name in ("GROQ_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"):
        monkeypatch.setenv(name, marker)
    monkeypatch.setenv("SMTP_PASSWORD", " ")
    monkeypatch.setenv("AUTO_DISCOVERY", "1")
    heartbeat = tmp_path / "heartbeat"
    monkeypatch.setenv("WORKER_HEARTBEAT_FILE", str(heartbeat))
    check_in()
    assert heartbeat.read_bytes() == b""
    response = client.get(url)
    assert marker not in response.text
    status = response.json()["worker"]
    assert status["state"] == "recent" and status["auto_discovery"]
    assert status["telegram"] and not status["email"] and status["providers"]["groq"]
    monkeypatch.delenv("TELEGRAM_CHAT_ID")
    check_in()
    assert not client.get(url).json()["worker"]["telegram"]
    with get_session_factory().begin() as db:
        db.get(WorkerStatus, 1).checked_at = datetime.now(UTC) - timedelta(minutes=11)
    stale = client.get(url).json()["worker"]
    assert stale["state"] == "stale" and "providers" not in stale and "telegram" not in stale


def test_private_match_reservation(database, monkeypatch):
    from datetime import UTC, datetime, timedelta
    from uuid import uuid4

    from sqlalchemy.orm import sessionmaker

    from app import shortlist
    from app.api.v1 import core
    from app.discovery import store
    from app.discovery.normalizer import normalize_posting
    from app.discovery.schemas import RawPosting
    from app.models import Resume

    with get_engine().connect() as connection, connection.begin() as outer:
        sessions = sessionmaker(bind=connection, join_transaction_mode="create_savepoint")
        for module in (shortlist, core, store):
            monkeypatch.setattr(module, "get_session_factory", lambda: sessions)
        core.patch_preferences(
            Preferences(
                roles=["Software Engineer (SWE)"],
                notifications={"telegram": True, "match_alerts": True, "threshold": 100},
            )
        )
        now = datetime.now(UTC)
        item = normalize_posting(
            RawPosting(
                title="Software Engineer Intern",
                company="Example",
                location="Delhi, India",
                description="Python SQL",
                external_id=uuid4().hex,
                source_provider="gmail",
                source_name="Test",
                source_key="example",
            ),
            now,
        )
        item.id = str(uuid4())
        store.merge([item])
        with sessions.begin() as db:
            db.add(Resume(name="secret.pdf", digest=uuid4().hex, content="Python SQL"))
        assert not shortlist.refresh_matches(now, False)
        assert any(i.id == item.id and i.best_match["score"] == 100 for i in store.listings())
        calls = shortlist.refresh_matches(now, True)
        assert any(key == "match:" + item.id for key, _, _ in calls)
        assert "secret.pdf" not in str(calls)
        assert not shortlist.refresh_matches(now + timedelta(minutes=5), True)
        store.set_status(item.id, "dismissed")
        shortlist.refresh_matches(now)
        assert not next(i for i in store.listings() if i.id == item.id).best_match
        outer.rollback()


def test_synthetic_job_to_telegram(database, monkeypatch):
    import asyncio
    import base64
    import json
    from types import SimpleNamespace
    from uuid import uuid4

    import httpx
    from sqlalchemy.orm import sessionmaker

    from app import shortlist
    from app.api.v1 import core
    from app.communications import dispatch, job_mail
    from app.discovery import store
    from app.models import MailConnection, Notice, Resume

    sent = []
    now = int(datetime.now(UTC).timestamp())
    message = "Software Engineer Intern\nSynthetic Mail\nPune, India\nSkills: Python, SQL, TensorFlow\nhttps://www.linkedin.com/jobs/view/999000123?track=private"
    payload = {
        "mimeType": "text/plain",
        "headers": [
            {"name": "From", "value": "alerts@linkedin.com"},
            {
                "name": "Authentication-Results",
                "value": "mx.google.com; dmarc=pass header.from=linkedin.com",
            },
        ],
        "body": {"data": base64.urlsafe_b64encode(message.encode()).decode()},
    }

    async def fake_headers(self, account):
        return {}

    async def fake_get(self, client, url, headers):
        req = httpx.Request("GET", url)
        if req.url.path.endswith("/labels"):
            data = {"labels": [{"name": job_mail.LABEL, "id": "L"}]}
        elif req.url.path.endswith("/messages"):
            data = {"messages": [{"id": "m1"}, {"id": "m2"}]}
        else:
            data = {"payload": payload, "labelIds": ["L"], "internalDate": str((now - 120) * 1000)}
        return httpx.Response(200, json=data, request=req)

    def telegram(request):
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"ok": True})

    async def skip_interviews():
        return None

    with get_engine().connect() as connection, connection.begin() as outer:
        sessions = sessionmaker(bind=connection, join_transaction_mode="create_savepoint")
        for module in (shortlist, core, store, dispatch, job_mail):
            monkeypatch.setattr(module, "get_session_factory", lambda: sessions)
        monkeypatch.setattr(dispatch, "sync", skip_interviews)
        monkeypatch.setattr(
            job_mail, "gateway", lambda: SimpleNamespace(store=SimpleNamespace(loaded="test"))
        )
        monkeypatch.setattr(job_mail.GmailSyncAdapter, "_auth_headers", fake_headers)
        monkeypatch.setattr(job_mail.GmailSyncAdapter, "_get_json", fake_get)
        monkeypatch.setenv("TELEGRAM_CHAT_ID", "111")
        monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "synthetic")
        tg = dispatch.adapters()["telegram"]
        tg._transport = httpx.MockTransport(telegram)
        monkeypatch.setattr(dispatch, "adapters", lambda: {"telegram": tg})
        core.patch_preferences(
            Preferences(
                gmail_jobs=True,
                roles=["Software Engineer (SWE)"],
                notifications={
                    "match_alerts": True,
                    "telegram": True,
                    "email": False,
                    "threshold": 67,
                    "quiet_start": 0,
                    "quiet_end": 0,
                    "digest": True,
                    "digest_hour": (datetime.now(dispatch.IST).hour + 4) % 24,
                },
            )
        )
        with sessions.begin() as db:
            db.merge(
                MailConnection(
                    id=1, encrypted="test", cursor="untouched", jobs_cursor={"after": now - 600}
                )
            )
            winner = Resume(
                id=uuid4(),
                name="hidden.pdf",
                digest=uuid4().hex,
                content="Built PyTorch services using Python and SQL",
            )
            uid = winner.id
            db.add(winner)
            db.add(Resume(name="alternative.pdf", digest=uuid4().hex, content="Python and SQL"))
        for _ in range(2):
            asyncio.run(dispatch.tick())
        (item,) = [i for i in store.listings() if i.company == "Synthetic Mail"]
        assert item.best_match["resume_id"] == str(uid) and item.best_match["score"] == 67
        assert len(sent) == 1 and uid.hex[:8] in sent[0]["text"]
        assert "hidden.pdf" not in str(sent) and "private" not in str(sent)
        with sessions() as db:
            account = db.get(MailConnection, 1)
            assert account.cursor == "untouched" and account.jobs_cursor["after"] > now - 120
            assert db.get(Notice, "match:" + item.id).delivery == {"telegram": "delivered"}
        outer.rollback()


def test_persistent_rankings(database, monkeypatch):
    from io import BytesIO
    from uuid import UUID

    from docx import Document

    from app import rankings
    from app.models import Shortlist

    client = TestClient(app, base_url="http://testserver/api/v1/", headers={"X-TiroKors": "1"})
    _setup_and_login(client, database)
    prefix = "Ranking" + secrets.token_hex(5)

    def listing(skills):
        response = client.post(
            "opportunities/import",
            json={
                "title": "Software Engineer Intern",
                "company": prefix + secrets.token_hex(3),
                "location": "India",
                "description": skills,
            },
        )
        assert response.status_code == 201
        return response.json()["id"]

    def upload(name, skills):
        buf = BytesIO()
        doc = Document()
        doc.add_paragraph("Synthetic student project experience with " + skills)
        doc.save(buf)
        return client.post("resumes", files={"file": (name, buf.getvalue())}).json()["id"]

    def listings(**params):
        return client.get("opportunities", params={"q": prefix, **params}).json()["items"]

    # Keep this fixture independent of other resumes in the shared test database.
    original = rankings.snapshots
    monkeypatch.setattr(
        rankings, "snapshots", lambda db: [r for r in original(db) if r.name.startswith(prefix)]
    )
    first = listing("Python SQL")
    other = listing("React SQL Git")
    unscored = listing("Work on internal projects")
    zero = listing("Docker Kubernetes")
    py = upload(prefix + "-py.docx", "Python SQL")
    js = upload(prefix + "-js.docx", "React Git")
    assert [r["id"] for r in listings()] == [first, other, zero, unscored]
    assert [r["best_match"]["score"] for r in listings(min_score=1)] == [100, 67]
    assert listings()[0]["best_match"]["resume_id"] == py
    assert listings()[1]["best_match"]["resume_id"] == js
    assert listings()[-1]["best_match"] is None
    assert listings(sort="newest")[0]["id"] == zero
    with get_session_factory()() as db:
        assert [r["score"] for r in db.get(Shortlist, UUID(first)).reports] == [100, 0]
    with monkeypatch.context() as m:
        m.setattr(rankings, "score", lambda *a, **k: pytest.fail("recomputed cached report"))
        for _ in range(2):
            assert listings()[0]["best_match"]["score"] == 100
            assert client.get(f"opportunities/{other}/resume-ranking").json()[0]["id"] == js
    assert client.get("opportunities?min_score=101").status_code == 422
    assert client.patch("preferences", json={"match_minimum": 80, "match_sort": "match"}).is_success
    assert client.get("preferences").json()["match_minimum"] == 80
    assert client.patch("preferences", json={"match_minimum": 0}).is_success
    assert client.delete("resumes/" + py).status_code == 200
    assert listings()[0]["id"] == other
    assert next(r for r in listings() if r["id"] == first)["best_match"]["score"] == 0
    assert client.delete("resumes/" + js).status_code == 200
    assert all(r["best_match"] is None for r in listings())


def test_aicte_worker_resumes_from_completed_report(database, monkeypatch):
    import httpx

    from app.discovery import worker
    from app.discovery.connectors import aicte
    from app.discovery.registry import get_full_source_catalog
    from app.discovery.service import DiscoveryService

    monkeypatch.delenv("AICTE_PUBLIC_DISCOVERY", raising=False)
    cap = next(x for x in get_full_source_catalog() if x.provider == "aicte")
    pages = []

    async def no_delay(_):
        pass

    def handler(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\\nAllow: /")
        page = int(request.url.params["page"])
        pages.append(page)
        return httpx.Response(200, json={
            "items": [{"isOpen": False}], "page": page, "totalPages": 8, "pageSize": int(request.url.params["pageSize"]),
        })

    monkeypatch.setattr(aicte.asyncio, "sleep", no_delay)
    monkeypatch.setattr(worker, "DiscoveryService", lambda: DiscoveryService(
        catalog=[cap], transport=httpx.MockTransport(handler), use_db=False
    ))
    first = worker.discover({}, lambda: None)
    assert pages == list(range(1, 9))
    pages.clear()
    with get_session_factory().begin() as db:
        db.add(Task(kind="discovery", status="completed", report={**first, "aicte_next_page": 4},
                    idempotency_key=secrets.token_hex(20)))
    report = worker.discover({}, lambda: None)
    assert pages == [1, 4, 5]
    assert report["aicte_next_page"] == 6
    pages.clear()
    worker.discover({"full_sync": True}, lambda: None)
    assert pages == list(range(1, 9))


def test_full_sync_upgrades_pending_and_queues_once_behind_running(database):
    from app.discovery.worker import request_run

    factory = get_session_factory()
    pending = request_run()
    assert request_run(full_sync=True) == pending
    with factory.begin() as db:
        first = claim(db, ["discovery"])
        assert first.id == pending and first.payload["full_sync"]
    assert request_run(full_sync=True) == pending
    with factory.begin() as db:
        assert transition(db, pending, 1, "success")
    regular = request_run()
    with factory.begin() as db:
        current = claim(db, ["discovery"])
        assert current.id == regular and not current.payload["full_sync"]
    queued = request_run(full_sync=True)
    assert queued != regular
    assert request_run(full_sync=True) == queued
    assert request_run(interval_hours=2) == queued
    with factory.begin() as db:
        assert claim(db, ["discovery"]) is None
        assert transition(db, regular, 1, "success")
    with factory.begin() as db:
        followup = claim(db, ["discovery"])
        assert followup.id == queued and followup.payload["full_sync"]
        assert transition(db, queued, 1, "success")
