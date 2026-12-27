import asyncio

import httpx
import pytest

from app.discovery.normalizer import extract_skills
from app.discovery.registry import get_full_source_catalog
from app.discovery.risk import warnings
from app.discovery.service import DiscoveryService
from app.matching import score


@pytest.mark.parametrize(
    "text",
    [
        "Pay a refundable deposit",
        "Registration fee: INR 500",
        "Share your OTP",
        "Send your Aadhaar",
        "Guaranteed placement",
        "Contact via WhatsApp",
    ],
)
def test_review_indicators_do_not_echo_listing(text):
    result = warnings("QA Intern", text, None)
    assert result and text not in result


def test_warnings_do_not_treat_disclaimers_as_requests():
    assert not warnings(
        "Intern", "We never ask applicants to pay a registration fee. Do not share an OTP.", None
    )
    assert not warnings(
        "Intern", "Free training provided.", "https://example.org/a", "https://example.org/b"
    )
    assert len(warnings("Intern", "", "https://example.org/a", "https://bit.ly/example")) == 2
    assert warnings("Intern", None, "http://example.org")


def test_cs_skills_and_resume_aliases():
    skills = extract_skills("JavaScript, C++, C#, Node.js, Internet of Things, Kubernetes, SQL")
    assert set(skills) == {"JavaScript", "C++", "C#", "Node.js", "IoT", "Kubernetes", "SQL"}
    assert score("JS C++ C# nodejs IoT K8s SQL", skills)["score"] == 100
    assert extract_skills("React.js") == ["React"]
    assert "Java" not in extract_skills("JavaScript")
    assert score("C++", ["C"])["score"] == 0


@pytest.mark.parametrize("failure", [True, False])
def test_india_first_postings_and_bounded_details(failure):
    requests = []

    def handler(request):
        requests.append(request.url)
        assert request.url.host == "api.smartrecruiters.com"
        if request.url.path.endswith("/postings"):
            assert request.url.params["country"] == "in"
            return httpx.Response(
                200,
                json={
                    "content": [
                        {
                            "id": "101",
                            "name": "Firmware Intern",
                            "location": {"city": "Pune", "country": "in"},
                            "ref": "https://example.invalid/untrusted",
                        },
                        {"id": "102", "name": "Sales Intern", "location": {"country": "in"}},
                        {
                            "id": "103",
                            "name": "Firmware Intern",
                            "location": {"country": "us", "city": "Boston"},
                        },
                    ]
                },
            )
        assert request.url.path.endswith("/postings/101")
        if failure:
            return httpx.Response(404)
        return httpx.Response(
            200,
            json={
                "jobAd": {
                    "sections": {
                        "qualifications": {"text": "<p>C++ and RTOS</p>"},
                        "jobDescription": {"text": "Internship in Pune, INR 25000 per month"},
                    }
                }
            },
        )

    source = next(
        s for s in get_full_source_catalog() if s.provider == "smartrecruiters" and s.enabled
    )
    service = DiscoveryService(
        catalog=[source], transport=httpx.MockTransport(handler), use_db=False
    )
    report = asyncio.run(
        service.run_discovery(preferences={"roles": ["Firmware"], "stipend_min_inr": 20000})
    )
    assert len(requests) == 2
    assert report.created_count == (0 if failure else 1)
    assert service.list_sources()[0].status == ("degraded" if failure else "operational")
    if not failure:
        item = service.list_opportunities()[0]
        assert set(item.required_skills) >= {"RTOS", "C++"}
        assert item.stipend_min == 25000
