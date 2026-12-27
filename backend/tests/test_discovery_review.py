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


def test_duration_range_and_preferred_sort():
    from app.discovery.quality.internship import evaluate_internship_eligibility
    from app.discovery.schemas import ManualImportPayload
    from app.discovery.screen import preference_rejection

    svc = DiscoveryService(use_db=False, catalog=[])
    svc._preferences["preferred_skills"] = ["Kubernetes", "Python"]
    for title, skills in [("Cloud Intern", "K8s Python"), ("AI Intern", "Python")]:
        svc.import_manual(
            ManualImportPayload(title=title, description=skills, location="Pune", company="Example")
        )
    ranked = svc.list_opportunities(sort="preferred")
    assert [r.title for r in ranked] == ["Cloud Intern", "AI Intern"]
    assert not svc.list_opportunities()[0].preferred_skills
    candidate = ranked[0]
    candidate.internship_duration = evaluate_internship_eligibility(
        "Cloud Intern (3-6 months)"
    ).duration
    assert candidate.internship_duration == "3-6 months"
    assert not preference_rejection(candidate, {"duration_months": [5]})
    assert preference_rejection(candidate, {"duration_months": [2]}) == "duration"


def test_separate_posting_ids_and_updated_description():
    from app.discovery.deduplication import deduplicate_opportunities
    from app.discovery.normalizer import normalize_posting
    from app.discovery.schemas import RawPosting

    first = normalize_posting(
        RawPosting(
            title="QA Intern",
            company="Example",
            location="India",
            source_provider="lever",
            source_key="test",
            source_name="Example",
            external_id="1",
            apply_url="https://example.invalid/1",
            description="Python",
        )
    )
    second = first.model_copy(
        update={"external_id": "2", "apply_url": "https://example.invalid/2", "provenance": []}
    )
    both, created, _, _ = deduplicate_opportunities([], [first, second])
    assert created == 2
    first.listing_status = "saved"
    changed = first.model_copy(
        update={"description": "Pay a registration fee", "listing_status": "active"}
    )
    updated, created, _, _ = deduplicate_opportunities(both, [changed])
    assert not created and len(updated) == 2
    assert updated[0].review_warnings and updated[0].listing_status == "saved"


def test_explicit_foreign_locations_and_india_exclusions_override_ambiguous_signals():
    from app.discovery.quality.location import normalize_location_and_eligibility as locate

    for place in ("Hyderabad, Sindh, Pakistan", "Manila, NCR, Philippines", "Remote, US"):
        assert locate(place, title="Software Intern India Team").eligibility_status != "eligible"
        assert locate(place).eligibility_status != "eligible"
    for exclusion in ("India excluded", "India not eligible", "outside of India", "not open in India"):
        assert locate(f"Remote worldwide ({exclusion})").eligibility_status == "ineligible"
    for place in ("Mysuru", "Vizag", "Visakhapatnam", "Bhubaneswar", "Guwahati", "Mangalore"):
        assert locate(place).eligibility_status == "eligible"
    assert locate("Remote, US or India").eligibility_status == "eligible"
