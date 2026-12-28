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
