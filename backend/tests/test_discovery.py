"""Unit, connector fixture, deduplication, and API tests for TK-03 discovery engine."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.v1 import discovery as discovery_api
from app.discovery.base import ConnectorConfig, redact_sensitive, validate_allowed_host
from app.discovery.connectors import AshbyConnector, GreenhouseConnector, LeverConnector
from app.discovery.deduplication import canonicalize_url, deduplicate_opportunities
from app.discovery.eligibility import evaluate_india_eligibility
from app.discovery.filters import classify_role_category, is_internship_posting
from app.discovery.normalizer import (
    classify_work_mode,
    extract_inr_stipend,
    normalize_posting,
    sanitize_html_text,
)
from app.discovery.registry import get_full_source_catalog
from app.discovery.schemas import ManualImportPayload, RawPosting, SourceCapability
from app.discovery.service import DiscoveryService
from app.main import app


def test_ssrf_host_allowlist_blocks_arbitrary_urls():
    assert validate_allowed_host("https://boards-api.greenhouse.io/v1/boards/demo/jobs")
    with pytest.raises(ValueError):
        validate_allowed_host("http://boards-api.greenhouse.io/v1/boards/demo/jobs")
    with pytest.raises(ValueError):
        validate_allowed_host("https://169.254.169.254/latest/meta-data/")
    with pytest.raises(ValueError):
        validate_allowed_host("https://evil.example.com/jobs")


def test_redact_sensitive_removes_tokens():
    raw = "Failed calling endpoint with api_key=secret123 token=abc.def"
    redacted = redact_sensitive(raw)
    assert "secret123" not in redacted
    assert "abc.def" not in redacted
    assert "[REDACTED]" in redacted


def test_html_sanitization_and_stipend_extraction():
    cleaned = sanitize_html_text("<p>Build <b>RAG</b> agents.</p><br><li>Stipend: ₹ 35,000 - 50,000 / month</li>")
    assert cleaned is not None
    assert "<p>" not in cleaned
    assert "Build RAG agents." in cleaned

    s_min, s_max, curr, period = extract_inr_stipend(cleaned)
    assert (s_min, s_max, curr, period) == (35000, 50000, "INR", "month")

    # Unknown stipend must remain None (unknown != unpaid)
    assert extract_inr_stipend("Competitive compensation") == (None, None, None, None)


def test_internship_filter_and_role_classification():
    assert is_internship_posting("AI Engineering Intern", None, None) is True
    assert is_internship_posting("Machine Learning Summer Intern", "Intern", None) is True
    assert is_internship_posting("Senior Machine Learning Engineer", "Full-time", None) is False
    assert is_internship_posting("Staff Data Scientist", None, None) is False

    raw = RawPosting(
        external_id="1",
        title="Agentic AI & RAG Intern",
        company="DemoAI",
        location="Bengaluru, India",
        description="Work on LangGraph multi-agent workflows and Python FastAPI services.",
        source_name="Greenhouse (DemoAI)",
        source_provider="greenhouse",
        source_key="demo",
    )
    norm = normalize_posting(raw)
    assert classify_role_category(norm) == "Agentic AI"
    assert classify_role_category(norm, excluded_keywords=["langgraph"]) is None


def test_india_eligibility_rules():
    def _make(location: str | None, work_mode: str = "onsite", title: str = "ML Intern"):
        raw = RawPosting(
            external_id="x",
            title=title,
            company="Acme",
            location=location,
            work_mode_hint=work_mode,
            source_name="Test",
            source_provider="greenhouse",
            source_key="acme",
        )
        return normalize_posting(raw)

    status_in, _, code_in = evaluate_india_eligibility(_make("Bengaluru, Karnataka, India"))
    assert status_in == "eligible"
    assert code_in == "IN"

    status_rem_in, _, code_rem_in = evaluate_india_eligibility(_make("Remote - India", "remote"))
    assert status_rem_in == "eligible"
    assert code_rem_in == "IN"

    status_us, _, _ = evaluate_india_eligibility(_make("San Francisco, CA, United States"))
    assert status_us == "ineligible"

    # Remote without explicit India must NOT be assumed eligible
    status_rem_ambig, _, _ = evaluate_india_eligibility(_make("Remote", "remote"))
    assert status_rem_ambig == "needs_review"

    status_none, _, _ = evaluate_india_eligibility(_make(None, "unknown"))
    assert status_none == "needs_review"


def test_work_mode_and_expired_deadline():
    assert classify_work_mode("hybrid", None, "Pune", "DS Intern") == "hybrid"
    assert classify_work_mode(None, True, "Remote", "ML Intern") == "remote"
    assert classify_work_mode(None, None, None, "ML Intern") == "unknown"

    past = datetime.now(UTC) - timedelta(days=2)
    raw = RawPosting(
        external_id="exp-1",
        title="Data Science Intern",
        company="Acme",
        location="Hyderabad, India",
        deadline=past,
        source_name="Test",
        source_provider="lever",
        source_key="acme",
    )
    norm = normalize_posting(raw)
    assert norm.listing_status == "expired"


def test_deduplication_across_repeat_runs_and_sources():
    assert (
        canonicalize_url("https://boards.greenhouse.io/acme/jobs/123/?utm_source=linkedin&ref=abc")
        == "https://boards.greenhouse.io/acme/jobs/123"
    )
    raw1 = RawPosting(
        external_id="gh-1",
        title="AI Intern",
        company="Acme AI",
        location="Bengaluru, India",
        apply_url="https://boards.greenhouse.io/acme/jobs/123?utm_source=x",
        source_name="Greenhouse (Acme)",
        source_provider="greenhouse",
        source_key="acme",
    )
    raw2 = RawPosting(
        external_id="lever-9",
        title="AI Intern",
        company="Acme AI",
        location="Bengaluru, India",
        apply_url="https://boards.greenhouse.io/acme/jobs/123",
        source_name="Lever (Acme)",
        source_provider="lever",
        source_key="acme",
    )
    n1 = normalize_posting(raw1)
    n2 = normalize_posting(raw2)

    merged, created, updated, deduped = deduplicate_opportunities([], [n1])
    assert (created, updated, deduped) == (1, 0, 0)
    merged2, created2, updated2, deduped2 = deduplicate_opportunities(merged, [n1, n2])
    assert len(merged2) == 1
    assert (created2, updated2, deduped2) == (0, 2, 2)
    assert len(merged2[0].provenance) == 2


def test_connectors_with_mock_transport_and_service_resilience():
    async def _run() -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            host = request.url.host
            if host == "boards-api.greenhouse.io":
                if "broken" in str(request.url):
                    return httpx.Response(500, text="server error")
                return httpx.Response(
                    200,
                    json={
                        "jobs": [
                            {
                                "id": 101,
                                "title": "Machine Learning Intern",
                                "location": {"name": "Bengaluru, India"},
                                "absolute_url": "https://boards.greenhouse.io/demo/jobs/101",
                                "updated_at": "2026-12-20T10:00:00Z",
                                "content": "<p>Python and PyTorch internship. Stipend: ₹40,000/month</p>",
                            },
                            {
                                "id": 102,
                                "title": "Senior Staff ML Engineer",
                                "location": {"name": "Bengaluru, India"},
                                "absolute_url": "https://boards.greenhouse.io/demo/jobs/102",
                                "content": "<p>10+ years experience</p>",
                            },
                        ]
                    },
                )
            if host == "api.lever.co":
                return httpx.Response(
                    200,
                    json=[
                        {
                            "id": "lev-1",
                            "text": "Data Analytics Intern",
                            "categories": {"location": "Remote - India", "commitment": "Intern"},
                            "workplaceType": "remote",
                            "descriptionPlain": "SQL and Python analytics role.",
                            "applyUrl": "https://jobs.lever.co/demo/lev-1/apply",
                            "hostedUrl": "https://jobs.lever.co/demo/lev-1",
                            "createdAt": 1766000000000,
                        }
                    ],
                )
            if host == "api.ashbyhq.com":
                return httpx.Response(
                    200,
                    json={
                        "jobs": [
                            {
                                "id": "ash-1",
                                "title": "Generative AI Research Intern",
                                "location": "Hyderabad, India",
                                "workplaceType": "Hybrid",
                                "employmentType": "Intern",
                                "descriptionPlain": "LLM and RAG research.",
                                "applyUrl": "https://jobs.ashbyhq.com/demo/ash-1/apply",
                                "jobUrl": "https://jobs.ashbyhq.com/demo/ash-1",
                                "publishedAt": "2026-12-21T08:00:00Z",
                            }
                        ]
                    },
                )
            return httpx.Response(404)

        transport = httpx.MockTransport(handler)
        cfg = ConnectorConfig(max_retries=0)

        gh_posts = await GreenhouseConnector(cfg, transport).fetch_postings("demo", "DemoCo")
        lv_posts = await LeverConnector(cfg, transport).fetch_postings("demo", "DemoCo")
        as_posts = await AshbyConnector(cfg, transport).fetch_postings("demo", "DemoCo")
        assert len(gh_posts) == 2
        assert len(lv_posts) == 1
        assert len(as_posts) == 1

        catalog = [
            SourceCapability(
                provider="greenhouse",
                external_key="demo",
                display_name="DemoGH",
                policy_status="verified",
                integration_method="GH API",
                availability="Public",
                usage_restrictions="None",
                rate_limit_note="1/s",
                data_quality="High",
                enabled=True,
            ),
            SourceCapability(
                provider="greenhouse",
                external_key="broken",
                display_name="BrokenGH",
                policy_status="verified",
                integration_method="GH API",
                availability="Public",
                usage_restrictions="None",
                rate_limit_note="1/s",
                data_quality="High",
                enabled=True,
            ),
            SourceCapability(
                provider="lever",
                external_key="demo",
                display_name="DemoLever",
                policy_status="verified",
                integration_method="Lever API",
                availability="Public",
                usage_restrictions="None",
                rate_limit_note="1/s",
                data_quality="High",
                enabled=True,
            ),
            SourceCapability(
                provider="ashby",
                external_key="demo",
                display_name="DemoAshby",
                policy_status="verified",
                integration_method="Ashby API",
                availability="Public",
                usage_restrictions="None",
                rate_limit_note="1/s",
                data_quality="High",
                enabled=True,
            ),
        ]

        service = DiscoveryService(catalog=catalog, config=cfg, transport=transport, use_db=False)
        run1 = await service.run_discovery()
        assert run1.sources_checked == 4
        assert run1.sources_succeeded == 3
        assert run1.sources_failed == 1
        assert run1.created_count == 3
        assert len(run1.errors) == 1

        # Repeat run must deduplicate, not create duplicates
        run2 = await service.run_discovery()
        assert run2.created_count == 0
        assert run2.deduplicated_count == 3
        assert len(service.list_opportunities()) == 3

    asyncio.run(_run())


def test_source_catalog_honestly_marks_unsupported_portals():
    catalog = get_full_source_catalog()
    by_provider = {s.provider: s for s in catalog}
    assert len(catalog) >= 25
    assert by_provider["linkedin"].policy_status == "unsupported"
    assert by_provider["internshala"].policy_status == "unsupported"
    assert by_provider["aicte"].policy_status == "unsupported"
    assert by_provider["manual"].policy_status == "manual_only"


def test_api_endpoints_import_filter_lifecycle_and_preferences(monkeypatch):
    service = DiscoveryService(use_db=False)
    monkeypatch.setattr(discovery_api, "get_discovery_service", lambda: service)

    from app.core.owner import require_owner
    monkeypatch.setitem(app.dependency_overrides, require_owner, lambda: None)
    client = TestClient(app)

    # Empty state initially
    resp = client.get("/api/v1/opportunities")
    assert resp.status_code == 200
    assert resp.json() == {"items": [], "total": 0}

    # Manual import
    imp = client.post(
        "/api/v1/opportunities/import",
        json=json.loads(
            ManualImportPayload(
                title="AI Engineering Intern",
                company="Sarvam AI",
                location="Bengaluru, India",
                work_mode="onsite",
                stipend_min=40000,
                stipend_max=60000,
                currency="INR",
                stipend_period="month",
                description="Build LLM agents with Python and FastAPI.",
            ).model_dump_json()
        ),
    )
    assert imp.status_code == 201
    opp_id = imp.json()["id"]
    assert imp.json()["eligibility_status"] == "eligible"

    # Search and filter
    filtered = client.get("/api/v1/opportunities", params={"q": "Sarvam", "work_mode": "onsite"})
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1

    # Save lifecycle
    saved = client.patch(f"/api/v1/opportunities/{opp_id}/lifecycle", json={"status": "saved"})
    assert saved.status_code == 200
    assert saved.json()["listing_status"] == "saved"

    # Sources endpoint
    sources = client.get("/api/v1/sources")
    assert sources.status_code == 200
    assert len(sources.json()["items"]) >= 25


def test_run_discovery_with_injected_preferences():
    async def _run() -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    "jobs": [
                        {
                            "id": 201,
                            "title": "Machine Learning Intern",
                            "location": {"name": "Bengaluru, India"},
                            "absolute_url": "https://boards.greenhouse.io/demo/jobs/201",
                            "content": "<p>Requires Rust and PyTorch.</p>",
                        }
                    ]
                },
            )

        transport = httpx.MockTransport(handler)
        cfg = ConnectorConfig(max_retries=0)
        catalog = [
            SourceCapability(
                provider="greenhouse",
                external_key="demo",
                display_name="DemoGH",
                policy_status="verified",
                integration_method="GH API",
                availability="Public",
                usage_restrictions="None",
                rate_limit_note="1/s",
                data_quality="High",
                enabled=True,
            )
        ]
        service = DiscoveryService(catalog=catalog, config=cfg, transport=transport, use_db=False)
        res = await service.run_discovery(preferences={"excluded_keywords": ["rust"]})
        assert res.internships_kept == 1
        assert res.india_eligible_kept == 0
        assert service.list_opportunities() == []

    asyncio.run(_run())
