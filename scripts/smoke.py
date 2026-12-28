"""Run against the disposable CI Compose stack only."""

import json
import os
import subprocess
import time
from http.cookiejar import CookieJar
from urllib.request import HTTPCookieProcessor, Request, build_opener

client = build_opener(HTTPCookieProcessor(CookieJar()))


def call(path, body=None, **headers):
    req = Request(
        "http://127.0.0.1:8080/api/v1/" + path,
        data=body
        if isinstance(body, bytes)
        else json.dumps(body).encode()
        if body is not None
        else None,
        headers={"X-TiroKors": "1", "Content-Type": "application/json", **headers},
    )
    with client.open(req, timeout=10) as response:
        return json.load(response)


if __name__ == "__main__":
    bootstrap = os.environ.get("BOOTSTRAP_SECRET") or os.environ["OWNER_TOKEN"]
    password = os.environ.get("SMOKE_TEST_PASSWORD") or "synthetic-smoke-passphrase-2026"
    status = call("auth/session")
    if status.get("setup_required"):
        setup = call(
            "auth/setup",
            {"bootstrap_secret": bootstrap, "password": password, "confirm_password": password},
        )
        assert setup["setup_pending_ack"]
        assert call(
            "auth/setup/acknowledge",
            {"ack_token": setup["ack_token"], "acknowledged": True},
        )["authenticated"]
    assert call("auth/login", {"password": password})["authenticated"]
    assert call("auth/session")["authenticated"]
    data = {
        "title": "Data Science Intern",
        "company": "Synthetic CI",
        "location": "Mumbai, India",
        "description": "Python and SQL",
    }
    saved = call("opportunities/import", data)
    assert saved["id"] == call("opportunities/import", data)["id"]
    assert call("opportunities?q=Synthetic")["total"] == 1
    pdf = subprocess.check_output(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "backend",
            "python",
            "-c",
            "import sys; from app.documents import StructuredResume, render_pdf_bytes; sys.stdout.buffer.write(render_pdf_bytes(StructuredResume(candidate_name='Synthetic Candidate',projects=['Synthetic training project using Python'],source_sha256='synthetic')))",
        ]
    )
    upload = (
        b'--tkboundary\r\nContent-Disposition: form-data; name="file"; filename="synthetic.pdf"\r\n'
        b"Content-Type: application/pdf\r\n\r\n" + pdf + b"\r\n--tkboundary--\r\n"
    )
    row = call(
        "resumes",
        upload,
        **{"Content-Type": "multipart/form-data; boundary=tkboundary"},
    )
    job = call(f"opportunities/{saved['id']}/match", {"resume_id": row["id"]})
    for _ in range(30):
        task = call(f"tasks/{job['task_id']}")
        if task["status"] in ("completed", "failed"):
            break
        time.sleep(1)
    assert task["status"] == "completed"
    assert task["summary"]["score"] == 50 and task["summary"]["missing"] == ["SQL"]
    path = f"opportunities/{saved['id']}/materials/{row['id']}"
    assert call(path)["can_export"]
    for fmt, signature in [("docx", b"PK"), ("pdf", b"%PDF")]:
        with client.open(
            "http://127.0.0.1:8080/api/v1/" + path + "?format=" + fmt, timeout=15
        ) as res:
            assert res.read().startswith(signature)
    draft = call(
        "applications",
        {
            "opportunity_id": saved["id"],
            "resume_id": row["id"],
            "destination": "https://example.invalid/synthetic",
            "cover_letter": "Synthetic smoke test",
        },
    )
    path = "applications/" + draft["id"]
    payload = {
        "payload_hash": draft["draftPayload"]["payloadHash"],
        "revision": draft["revision"],
    }
    approved = call(path + "/approve", payload)
    assert approved["status"] == "approved"
    recorded = call(
        path + "/confirm",
        {**payload, "revision": approved["revision"], "outcome": "failed"},
    )
    assert recorded["status"] == "failed" and not recorded["approvalState"]["approved"]
    assert len(call(path + "/history")) == 3
    inbox = call("notifications")
    assert inbox["items"]
    assert inbox["worker"]["state"] == "recent"
    assert not inbox["worker"]["telegram"] and not inbox["worker"]["email"]
    assert call("analytics?format=json")
    assert not call("auth/logout", {})["authenticated"]
