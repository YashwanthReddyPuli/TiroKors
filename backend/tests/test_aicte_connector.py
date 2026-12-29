"""Synthetic connector contracts; no external traffic or personal data."""

import asyncio
from datetime import UTC, datetime

import httpx
import pytest

from app.discovery import screen
from app.discovery.base import ConnectorError
from app.discovery.connectors import aicte
from app.discovery.connectors.aicte import AICTEConnector, parse_posting
from app.discovery.normalizer import normalize_posting
from app.discovery.registry import get_full_source_catalog
from app.discovery.service import DiscoveryService


def row(**changes):
    return {
        "id": "1-INTERNSHIPGOV_12345678",
        "title": "Machine Learning Intern",
        "organization": "Synthetic agency",
        "category": "Government",
        "location": "Pan India",
        "mode": "Remote",
        "duration": "3 Months",
        "stipend": 10000,
        "stipendMax": 12000,
        "stipendDisplay": "₹10,000 / month",
        "skills": ["Python", "SQL"],
        "eligibility": ["B.Tech.", "B.E."],
        "deadline": "2099-01-01",
        "isOpen": True,
        **changes,
    }


def payload(page=1, pages=1, **changes):
    return {"page": page, "totalPages": pages, "pageSize": 12, "items": [row()], **changes}


@pytest.fixture(autouse=True)
def no_wait(monkeypatch):
    async def noop(_):
        pass

    monkeypatch.setattr(aicte.asyncio, "sleep", noop)


def test_fields_and_ambiguous_eligibility():
    posting = parse_posting(row())
    norm = normalize_posting(posting)
    screen.locate(norm)
    assert norm.deadline == datetime(2099, 1, 1, 18, 29, 59, 999999, UTC)
    assert norm.host_type == "government"
    assert norm.work_mode == "remote"
    assert norm.eligibility_status == "eligible"
    assert norm.stipend_min == 10000 and norm.stipend_max == 12000
    assert norm.stipend_period == "month"
    assert "Python" in norm.required_skills
    assert norm.academic_requirements.degrees == ["B.Tech.", "B.E."]
    ambiguous = parse_posting(row(category="TULIP", eligibility=["B.E.", "Equivalent", "CSE"]))
    assert ambiguous.host_type == "unknown"
    assert ambiguous.academic_requirements.degrees == []
    assert "Equivalent" in ambiguous.academic_requirements.evidence
    assert not ambiguous.academic_requirements.complete
    assert parse_posting(row(isOpen=False)) is None
    assert parse_posting(row(id="../admin")) is None


def test_bounded_pagination_and_no_session():
    calls = []

    def handler(req):
        calls.append(req)
        assert req.url.host == "internship.aicte-india.org"
        assert "cookie" not in req.headers and "authorization" not in req.headers
        if req.url.path == "/robots.txt":
            return httpx.Response(
                200, text="User-agent: *\nAllow: /", headers={"Set-Cookie": "x=y"}
            )
        assert req.url.path == "/api/v1/catalogue/internships"
        page = int(req.url.params["page"])
        assert req.url.params["sort"] == "newest"
        assert req.url.params["pageSize"] == "12"
        return httpx.Response(200, json=payload(page, 99), headers={"Set-Cookie": "x=y"})

    connector = AICTEConnector(transport=httpx.MockTransport(handler))
    posts = asyncio.run(connector.fetch_postings("aicte-internship", "AICTE"))
    assert len(calls) == 4
    assert len(posts) == 1
    assert "3/99" in connector.coverage_note


@pytest.mark.parametrize("status", [301, 401, 403, 429, 503])
def test_stops_without_retry(status):
    calls = []

    def handler(req):
        calls.append(req)
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /")
        return httpx.Response(status, text="stop")

    connector = AICTEConnector(transport=httpx.MockTransport(handler))
    with pytest.raises(ConnectorError):
        asyncio.run(connector.fetch_postings("aicte-internship", "AICTE"))
    assert len(calls) == 2


def test_robots_blocks_listing():
    def handler(req):
        assert req.url.path == "/robots.txt"
        return httpx.Response(200, text="User-agent: *\nDisallow: /api/")

    connector = AICTEConnector(transport=httpx.MockTransport(handler))
    with pytest.raises(ConnectorError, match="robots policy"):
        asyncio.run(connector.fetch_postings("aicte-internship", "AICTE"))


def test_schema_change_stops():
    def handler(req):
        return (
            httpx.Response(200, text="User-agent: *\nAllow: /")
            if req.url.path == "/robots.txt"
            else httpx.Response(200, json={"unexpected": []})
        )

    connector = AICTEConnector(transport=httpx.MockTransport(handler))
    with pytest.raises(ConnectorError, match="schema changed"):
        asyncio.run(connector.fetch_postings("aicte-internship", "AICTE"))


def test_permission_flag_and_discovery_flow(monkeypatch):
    monkeypatch.delenv("AICTE_PUBLIC_DISCOVERY", raising=False)
    cap = next(x for x in get_full_source_catalog() if x.provider == "aicte")
    assert cap.enabled and cap.policy_status == "unverified"
    monkeypatch.setenv("AICTE_PUBLIC_DISCOVERY", "0")
    cap = next(x for x in get_full_source_catalog() if x.provider == "aicte")
    assert not cap.enabled and cap.policy_status == "unverified"
    monkeypatch.setenv("AICTE_PUBLIC_DISCOVERY", "1")
    cap = next(x for x in get_full_source_catalog() if x.provider == "aicte")
    assert cap.enabled and cap.policy_status == "unverified"

    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /")
        return httpx.Response(
            200,
            json=payload(
                items=[
                    row(),
                    row(id="1-INTERNSHIP_12345679", title="Marketing Intern"),
                    row(id="1-INTERNSHIP_12345680", deadline="2000-01-01"),
                ]
            ),
        )

    service = DiscoveryService(catalog=[cap], use_db=False, transport=httpx.MockTransport(handler))
    result = asyncio.run(service.run_discovery())
    assert result.created_count == 1
    assert len(service.list_opportunities(source="aicte")) == 1
    assert result.rejection_counts["expired"] == 1


def test_rotation_resumes_wraps_and_preserves_position_on_error():
    pages = []
    block = False

    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /")
        page = int(req.url.params["page"])
        pages.append(page)
        if block and page == 5:
            return httpx.Response(429)
        return httpx.Response(200, json=payload(page, 6))

    connector = AICTEConnector(transport=httpx.MockTransport(handler))

    def scan():
        asyncio.run(connector.fetch_postings("aicte-internship", "AICTE"))

    scan()
    assert connector.next_page == 4
    block = True
    with pytest.raises(ConnectorError):
        scan()
    assert connector.next_page == 4
    block = False
    scan()
    scan()
    assert connector.next_page == 2
    assert pages == [1, 2, 3, 1, 4, 5, 1, 4, 5, 1, 6]


def test_filtered_full_sync_beyond_first_36_and_repeat():
    pages = []

    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /")
        params = req.url.params
        assert params["skills"] == "Python,SQL"
        assert params["mode"] == "Remote"
        assert params["pageSize"] == "50"
        page = int(params["page"])
        pages.append(page)
        items = [
            row(id=f"1-INTERNSHIP_{i:08d}", title="Research Intern", skills=["Python"])
            for i in range((page - 1) * 50, min(page * 50, 186))
        ]
        return httpx.Response(
            200,
            json=payload(
                page,
                4,
                items=items,
                total=186,
                pageSize=50,
                filters={"modes": ["Remote"], "skills": ["Python", "SQL"]},
            ),
        )

    service = DiscoveryService(use_db=False, transport=httpx.MockTransport(handler))
    service.aicte.full_sync = True
    prefs = {"work_modes": ["remote"], "aicte_skills": ["Python", "SQL"]}
    for expected in (186, 0):
        result = asyncio.run(service.run_discovery(providers=["aicte"], preferences=prefs))
        assert result.raw_fetched == result.india_eligible_kept == 186
        assert result.created_count == expected
        assert not result.aicte_partial
        assert len(service.list_opportunities()) == 186
    assert pages == [1, 2, 3, 4] * 2


def test_reject_ignored_filter():
    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /")
        return httpx.Response(200, json=payload(filters={"skills": []}))

    connector = AICTEConnector(transport=httpx.MockTransport(handler))
    connector.filters = {"skills": "Python"}
    with pytest.raises(ConnectorError, match="ignored"):
        asyncio.run(connector.fetch_postings("aicte-internship", "AICTE"))


def test_title_and_location_regressions():
    from app.discovery.catalog import CS_ROLES, categories_for
    from app.discovery.quality.internship import evaluate_internship_eligibility as check

    assert check("AI for Lead Generation", employment_type="internship").is_internship
    assert not check("Lead Developer", employment_type="internship").is_internship
    listing = normalize_posting(
        parse_posting(
            row(
                title="Marketing Intern",
                location="Srinagar, Jammu and Kashmir",
                state="Jammu and Kashmir",
            )
        )
    )
    screen.locate(listing)
    assert listing.eligibility_status == "eligible"
    assert listing.location == "Srinagar, Jammu and Kashmir"
    assert not screen.catalogue_role(listing, ["Python"], categories_for(CS_ROLES), [])


@pytest.mark.parametrize(
    "amount,display,expected",
    [
        (0, "Unpaid", False),
        (4999, "₹4,999 / month", False),
        (5000, "₹5,000 / month", True),
        (10000, "₹10,000 / month", True),
        (60000, "₹60,000 / year", False),
        (None, "Negotiable", False),
    ],
)
def test_monthly_floor_and_existing_inbox(amount, display, expected):
    posting = parse_posting(
        row(
            stipend=amount,
            stipendDisplay=display,
            stipendMax=80000,
            description="Potential bonus INR 90000 per month",
        )
    )
    item = normalize_posting(posting)
    screen.locate(item)
    assert screen.compensation(item, 0) is expected
    assert not screen.compensation(item, 12000)
    service = DiscoveryService(use_db=False)
    service._opportunities = [item]
    assert bool(service.list_opportunities()) is expected
    item.source_provider = "lever"
    assert service.list_opportunities()
    assert screen.compensation(item, 0)
