import asyncio
import base64
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest
from pydantic import ValidationError

from app.api.v1.core import Preferences
from app.communications.job_mail import LABEL, job_url, parse_alert, read_page
from app.discovery.deduplication import deduplicate_opportunities
from app.shortlist import best_resume

NOW = datetime.now(UTC)
LINK = "https://www.linkedin.com/comm/jobs/view/12345678?tracking=private"
TEXT = "Software Engineer Intern\nExample Labs\nBengaluru, India\nSkills: Python, SQL\n" + LINK


def mail(body=TEXT, kind="text/plain"):
    return {
        "mimeType": kind,
        "headers": [
            {"name": "From", "value": "jobs@linkedin.com"},
            {
                "name": "Authentication-Results",
                "value": "mx.google.com; dmarc=pass (p=reject) header.from=linkedin.com",
            },
        ],
        "body": {"data": base64.urlsafe_b64encode(body.encode()).decode()},
    }


def test_alert_identity_and_privacy():
    prefs = Preferences()
    (one,) = parse_alert(mail(), prefs, NOW)
    assert one.apply_url == "https://www.linkedin.com/jobs/view/12345678"
    assert "private" not in one.model_dump_json()
    assert "Python" in one.required_skills and "SQL" in one.required_skills
    assert len(deduplicate_opportunities([one], parse_alert(mail(), prefs, NOW))[0]) == 1
    for bad in [
        "https://www.linkedin.com.evil.com/jobs/view/123456",
        "https://user@linkedin.com/jobs/view/123456",
        "http://linkedin.com/jobs/view/123456",
    ]:
        assert not job_url(bad, "linkedin.com")
    for changes in ("dmarc=fail", "dmarc=pass header.from=linkedin.com.evil"):
        payload = mail()
        payload["headers"][1]["value"] = "mx.google.com; " + changes
        assert not parse_alert(payload, prefs, NOW)


@pytest.mark.parametrize(
    "body",
    [
        TEXT.replace("Software Engineer", "Marketing"),
        TEXT.replace("Bengaluru, India", "London, UK"),
        TEXT.replace(" Intern", ""),
        TEXT.replace("Bengaluru, India", "Remote"),
    ],
)
def test_rejections(body):
    assert not parse_alert(mail(body), Preferences(), NOW)


def test_html_and_threshold():
    html = f'<a href="{LINK}">Software Engineer Intern</a><p>Example Labs</p><p>Delhi, India</p>'
    assert (
        len(
            parse_alert(
                mail(html + html.replace("12345678", "76543210"), "text/html"), Preferences(), NOW
            )
        )
        == 2
    )
    assert not Preferences().notifications.match_alerts
    for value in [0, 101, True]:
        with pytest.raises(ValidationError):
            Preferences(notifications={"threshold": value})


def test_best_resume():
    a, b, c = [SimpleNamespace(content=s) for s in ["Python", "SQL Python", "Python SQL"]]
    best, report = best_resume([a, b, c], ["Python", "SQL"])
    assert best is b and report["score"] == 100 and report["ai"] == "off"


def test_checkpoint_paging():
    class Stub:
        async def _get_json(self, client, url, headers):
            req = httpx.Request("GET", url)
            assert req.url.host == "gmail.googleapis.com"
            if req.url.path.endswith("/labels"):
                data = {"labels": [{"name": LABEL, "id": "L"}]}
            elif req.url.path.endswith("/messages"):
                assert req.url.params["labelIds"] == "L"
                data = (
                    {"messages": [{"id": "a"}], "nextPageToken": "next"}
                    if "pageToken" not in req.url.params
                    else {}
                )
            else:
                data = {"labelIds": ["L"], "internalDate": "2000", "payload": mail()}
            return httpx.Response(200, json=data, request=req)

    items, cursor = asyncio.run(read_page(None, Stub(), {}, {"after": 1}, Preferences(), NOW))
    assert len(items) == 1 and cursor["page"] == "next" and cursor["after"] == 1
    items, end = asyncio.run(read_page(None, Stub(), {}, cursor, Preferences(), NOW))
    assert not items and end == {"after": cursor["before"] - 1}


@pytest.mark.parametrize(
    "body",
    [
        "New job alert\nRole: Software Engineer Intern\nCompany: Example\nLocation: Delhi, India\nRequired skills: SQL, Python\n",
        "Software Engineer Intern at Example\nDelhi, India\nSkills: SQL, Python\n",
        "Software Engineer Intern\nExample · Delhi, India\nSkills: SQL, Python\n",
    ],
)
def test_more_card_layouts(body):
    (item,) = parse_alert(mail(body + LINK), Preferences(), NOW)
    assert (item.title, item.company, item.location) == (
        "Software Engineer Intern",
        "Example",
        "Delhi, India",
    )
    assert set(item.required_skills) == {"SQL", "Python"}


def test_gmail_token_recovery_and_deleted_message():
    calls = []

    class Stub:
        async def _get_json(self, client, url, headers):
            req = httpx.Request("GET", url)
            calls.append(req.url)
            if req.url.path.endswith("/labels"):
                data = {"labels": [{"name": LABEL, "id": "L"}]}
            elif "pageToken" in req.url.params:
                return httpx.Response(400, request=req)
            elif req.url.path.endswith("/messages"):
                data = {"messages": [{"id": "old"}, {"id": "live"}]}
            elif req.url.path.endswith("/old"):
                return httpx.Response(404, request=req)
            else:
                data = {"internalDate": "2000", "labelIds": ["L"], "payload": mail()}
            return httpx.Response(200, json=data, request=req)

    items, end = asyncio.run(
        read_page(
            None, Stub(), {}, {"after": 1, "before": 10, "page": "expired"}, Preferences(), NOW
        )
    )
    assert len(items) == 1 and end == {"after": 9}
    assert calls[1].params["q"] == calls[2].params["q"] == "after:1 before:10"


def test_alert_summary_is_bounded():
    from app.shortlist import alert_details

    (item,) = parse_alert(mail(), Preferences(), NOW)
    item.work_mode = "hybrid"
    item.stipend_min = 25000
    item.stipend_period = "month"
    item.currency = "INR"
    item.deadline = datetime(2027, 1, 1, 22, tzinfo=UTC)
    summary = alert_details(
        item,
        SimpleNamespace(resume_id=SimpleNamespace(hex="12345678private"), missing=["SQL"]),
        ["SQL", "Python"],
        ["SQL"],
    )
    for expected in [
        "₹25,000/month",
        "Hybrid",
        "02 Jan 2027",
        "Matched: Python",
        "Required gaps: SQL",
        "12345678",
    ]:
        assert expected in summary
    assert "private" not in summary and "https" not in summary


def test_explicit_requirements_break_ties():
    from app.matching import requirements

    required = requirements(
        "Minimum qualifications:\n- SQL\n- Python or Java\nPreferred: Docker\nAWS not required"
    )
    assert required == ["SQL"]
    a, b = [SimpleNamespace(content=s) for s in ("Python", "SQL")]
    winner, report = best_resume([a, b], ["Python", "SQL"], required)
    assert winner is b and report["score"] == 50
    assert best_resume([a, b], ["Python", "SQL"])[0] is a


@pytest.mark.parametrize(
    "start,end,digest,hour,routine,private",
    [
        (22, 7, 9, 22, False, False),
        (22, 7, 9, 7, False, True),
        (22, 7, 9, 9, True, True),
        (23, 8, 0, 8, True, True),
        (23, 8, 23, 0, False, False),
        (12, 15, 13, 15, True, True),
        (12, 15, 13, 14, False, False),
        (0, 0, 0, 0, True, True),
    ],
)
def test_delivery_schedule_ist(start, end, digest, hour, routine, private):
    from app.communications.dispatch import IST, delivery_due

    prefs = Preferences(
        notifications={"digest_hour": digest, "quiet_start": start, "quiet_end": end}
    ).notifications
    instant = datetime(2026, 12, 1, hour, 5, tzinfo=IST).astimezone(UTC)
    assert delivery_due(instant, prefs) is routine
    assert delivery_due(instant, prefs, private_match=True) is private
    prefs.digest = False
    assert delivery_due(instant, prefs) is private


@pytest.mark.parametrize("key", ["digest_hour", "quiet_start", "quiet_end"])
def test_invalid_hours(key):
    for bad in [-1, 24, True, "9"]:
        with pytest.raises(ValidationError):
            Preferences(notifications={key: bad})


@pytest.mark.parametrize(
    "domain,path",
    [
        ("foundit.in", "/job/test-intern-123456"),
        ("cutshort.io", "/job/Test-Intern-xYz123"),
        ("hirist.tech", "/j/test-intern-123456"),
        ("unstop.com", "/internships/test-intern-123456"),
        ("linkedin.com", "/jobs/view/123456"),
        ("indeed.com", "/viewjob?jk=12345678"),
        ("naukri.com", "/job-listings-test-123456"),
        ("internshala.com", "/internship/detail/test-123456"),
        ("wellfound.com", "/jobs/123456-test"),
    ],
)
def test_direct_links_and_labelled_fields(domain, path):
    link = f"https://{domain}{path}"
    payload = mail(
        f"Software Engineer Intern\nExample\nBengaluru, India\nWork mode: Hybrid\nRequired skills: Python, SQL\nStipend: ₹25,000/month\nView job: <{link}>"
    )
    for h in payload["headers"]:
        h["value"] = h["value"].replace("linkedin.com", domain)
    (item,) = parse_alert(payload, Preferences(), NOW)
    assert item.work_mode == "hybrid" and item.stipend_min == 25000
    assert "Required skills: Python, SQL" in item.description
    assert not parse_alert(payload, Preferences(stipend_min_inr=30000), NOW)
    assert not job_url(link.replace(domain, domain + ".example.invalid"), domain)


def test_split_anchor_multicard_and_attachments():
    card = f'<a href="{LINK}"><span>Software Engineer</span> <b>Intern</b></a><p>Example</p><p>Pune, India</p><p>Skills: Python, SQL</p>'
    payload = mail(
        card + card.replace("12345678", "76543210").replace("Pune, India", "London, UK"),
        "text/html",
    )
    (item,) = parse_alert(payload, Preferences(), NOW)
    assert item.title == "Software Engineer Intern" and item.location == "Pune, India"
    payload["filename"] = "ignored.html"
    assert not parse_alert(payload, Preferences(), NOW)


def test_transferable_experience_is_not_exact_coverage():
    from app.matching import score

    skills = ["Python", "TensorFlow"]
    resumes = [
        SimpleNamespace(content=s)
        for s in ("Python", "Python, Keras", "Trained classifiers using PyTorch and Python")
    ]
    winner, report = best_resume(resumes, skills)
    assert winner is resumes[2] and report["score"] == 50
    assert report["missing"] == ["TensorFlow"] and report["matched"] == ["Python"]
    assert report["related"] == [
        {"area": "Neural networks", "gap": "TensorFlow", "experience": "PyTorch", "project": True}
    ]
    assert not score("Python. No experience with PyTorch", skills)["related"]
    assert (
        best_resume([SimpleNamespace(content="TensorFlow Python"), *resumes], skills)[1]["score"]
        == 100
    )
    assert not score("Python and JavaScript", ["Java"])["related"]


def test_ranking_invalidates_when_listing_changes(monkeypatch):
    from uuid import uuid4

    from app import rankings
    from app.models import Shortlist

    uid = uuid4()
    item = SimpleNamespace(
        id=str(uid), title="Intern", description="Python SQL", listing_status="active"
    )
    resume = SimpleNamespace(id=uuid4(), content="Python SQL")
    monkeypatch.setattr(rankings, "snapshots", lambda db: [resume])
    cache = []
    db = SimpleNamespace(scalars=lambda stmt: cache, add=lambda row: cache.append(row))
    first = rankings.refresh(db, [item])[uid]
    assert isinstance(first, Shortlist) and first.score == 100
    previous = first.signature
    item.description = "Python Docker"
    changed = rankings.refresh(db, [item])[uid]
    assert changed.signature != previous and changed.score == 50
    assert changed.reports[0]["missing"] == ["Docker"]
