"""Synthetic regression tests for India-focused source expansion adapters and manifest."""

from __future__ import annotations

import asyncio

import httpx
import pytest

from app.discovery.base import ConnectorError
from app.discovery.india_expansion import (
    INDIA_EXPANSION_MANIFEST,
    ExpandedSourceMetadata,
    IndiaExpansionService,
    SmartRecruitersAdapter,
    to_source_capabilities,
)
from app.discovery.india_expansion.base import ExpansionHttpConfig, validate_expansion_host


def test_manifest_has_verified_boards_and_converts_to_capabilities():
    assert len(INDIA_EXPANSION_MANIFEST) >= 32
    for entry in INDIA_EXPANSION_MANIFEST:
        assert entry.connector_status == "verified"
        assert entry.official_careers_url.startswith("https://")
        assert entry.verification_date in {"2026-12-27", "2026-12-28"}
        assert entry.india_hiring_evidence

    caps = to_source_capabilities()
    assert len(caps) == len(INDIA_EXPANSION_MANIFEST)
    assert all(c.policy_status == "verified" and c.enabled for c in caps)


def test_expansion_host_allowlist_blocks_arbitrary_hosts():
    assert validate_expansion_host("https://api.smartrecruiters.com/v1/companies/Freshworks/postings")
    with pytest.raises(ConnectorError):
        validate_expansion_host("http://api.smartrecruiters.com/v1/companies/Freshworks/postings")
    with pytest.raises(ConnectorError):
        validate_expansion_host("https://evil.example.com/jobs")


def test_smartrecruiters_bounded_pagination_rate_limit_and_changed_schema():
    async def _run() -> None:
        calls = {"count": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            calls["count"] += 1
            if "ratelimited" in str(request.url):
                if calls["count"] == 1:
                    return httpx.Response(429, headers={"Retry-After": "0"})
                return httpx.Response(
                    200,
                    json={
                        "totalFound": 1,
                        "content": [
                            {
                                "id": "sr-1",
                                "name": "AI Research Intern",
                                "location": {"city": "Bengaluru", "country": "in", "remote": False},
                                "typeOfEmployment": {"label": "Intern"},
                                "releasedDate": "2026-12-20T10:00:00Z",
                            }
                        ],
                    },
                )
            if "changed" in str(request.url):
                return httpx.Response(200, json={"unexpected_key": []})
            offset = int(request.url.params.get("offset", "0"))
            if offset == 0:
                return httpx.Response(
                    200,
                    json={
                        "totalFound": 3,
                        "content": [
                            {
                                "id": "sr-p1",
                                "name": "Data Science Intern",
                                "location": {"city": "Chennai", "country": "in", "remote": False},
                                "typeOfEmployment": {"label": "Intern"},
                            },
                            {
                                "id": "sr-p2",
                                "name": "MLOps Intern",
                                "location": {"city": "Pune", "country": "in", "remote": True},
                                "typeOfEmployment": {"label": "Intern"},
                            },
                        ],
                    },
                )
            return httpx.Response(
                200,
                json={
                    "totalFound": 3,
                    "content": [
                        {
                            "id": "sr-p3",
                            "name": "Software Engineer",
                            "location": {"city": "Bengaluru", "country": "in", "remote": False},
                        }
                    ],
                },
            )

        transport = httpx.MockTransport(handler)
        cfg = ExpansionHttpConfig(page_size=2, max_pages=2, max_retries=1, backoff_base_seconds=0.0)
        adapter = SmartRecruitersAdapter(config=cfg, transport=transport)

        postings, pages = await adapter.fetch_postings("Freshworks", "Freshworks")
        assert pages == 2
        assert len(postings) == 3

        calls["count"] = 0
        rl_postings, _ = await adapter.fetch_postings("ratelimited", "RL")
        assert len(rl_postings) == 1

        with pytest.raises(ConnectorError) as exc_info:
            await adapter.fetch_postings("changed", "Changed")
        assert exc_info.value.error_type == "invalid_payload"

    asyncio.run(_run())


def test_india_expansion_service_isolates_source_failures():
    async def _run() -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if "broken" in str(request.url):
                return httpx.Response(500, text="upstream error")
            if "api.smartrecruiters.com" in str(request.url):
                return httpx.Response(
                    200,
                    json={
                        "totalFound": 1,
                        "content": [
                            {
                                "id": "sr-10",
                                "name": "Machine Learning Intern",
                                "location": {"city": "Bengaluru", "country": "in", "remote": False},
                                "typeOfEmployment": {"label": "Intern"},
                            }
                        ],
                    },
                )
            return httpx.Response(
                200,
                json={
                    "jobs": [
                        {
                            "id": 99,
                            "title": "AI Engineering Intern",
                            "location": {"name": "Hyderabad, India"},
                            "absolute_url": "https://boards.greenhouse.io/ok/jobs/99",
                            "content": "<p>Python and PyTorch internship.</p>",
                        }
                    ]
                },
            )

        manifest = [
            ExpandedSourceMetadata(
                company_name="OK GH",
                official_careers_url="https://example.com/ok",
                source_type="greenhouse",
                verified_board_id="ok",
                verification_date="2026-12-27",
                india_hiring_evidence="Synthetic",
                supported_pagination="Single",
                known_limitations="None",
            ),
            ExpandedSourceMetadata(
                company_name="Broken GH",
                official_careers_url="https://example.com/broken",
                source_type="greenhouse",
                verified_board_id="broken",
                verification_date="2026-12-27",
                india_hiring_evidence="Synthetic",
                supported_pagination="Single",
                known_limitations="None",
            ),
            ExpandedSourceMetadata(
                company_name="OK SR",
                official_careers_url="https://example.com/sr",
                source_type="smartrecruiters",
                verified_board_id="Freshworks",
                verification_date="2026-12-27",
                india_hiring_evidence="Synthetic",
                supported_pagination="Offset",
                known_limitations="None",
            ),
        ]

        cfg = ExpansionHttpConfig(max_retries=0)
        svc = IndiaExpansionService(manifest=manifest, config=cfg, transport=httpx.MockTransport(handler))
        report, items = await svc.run()
        assert report.sources_checked == 3
        assert report.sources_succeeded == 2
        assert report.sources_failed == 1
        assert report.total_india_eligible == 2
        assert len(items) == 2

    asyncio.run(_run())
