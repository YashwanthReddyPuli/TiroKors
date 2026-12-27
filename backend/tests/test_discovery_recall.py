"""Offline synthetic regression fixtures for TK-15 discovery recall audit."""

from __future__ import annotations

from app.discovery import screen
from app.discovery.deduplication import deduplicate_opportunities
from app.discovery.normalizer import normalize_posting
from app.discovery.quality.internship import evaluate_internship_eligibility
from app.discovery.schemas import RawPosting


def _raw(
    ext_id: str,
    title: str,
    location: str | None,
    *,
    company: str = "Synthetic Recall Corp",
    board_id: str = "syn",
    emp_type: str | None = "Intern",
    desc: str = "Synthetic internship fixture.",
) -> RawPosting:
    return RawPosting(
        external_id=ext_id,
        title=title,
        company=company,
        location=location,
        employment_type=emp_type,
        description=desc,
        apply_url=f"https://boards.greenhouse.io/{board_id}/jobs/{ext_id}",
        source_name="Synthetic",
        source_provider="greenhouse",
        source_key=board_id,
    )


def test_legitimate_non_tech_interns_and_non_intern_trainees_rejected():
    # Confirmed correct rejections observed in live pass (e.g., Paytm, Glean, Meesho)
    non_tech_titles = [
        ("paytm-1", "Talent Acquisition Intern", "Noida, Uttar Pradesh", "Intern"),
        ("tower-1", "HR Intern", "Gurgaon", "Intern"),
        ("swiggy-1", "Social Media Intern", "Mumbai, India", "Intern"),
    ]
    for eid, title, loc, emp in non_tech_titles:
        raw = _raw(eid, title, loc, emp_type=emp)
        item = normalize_posting(raw)
        screen.locate(item)
        assert item.eligibility_status == "eligible"
        assert screen.role(item, None, []) is None

    # Ambiguous / non-technical trainee and manager titles must be rejected as non-internships
    non_interns = [
        ("glean-1", "CA Industrial Trainee", "Bangalore, India", "Full-time"),
        (
            "meesho-1",
            "Assistant Manager - Business Finance | CA pass -out 2026",
            "Bangalore, Karnataka",
            "Full-time",
        ),
        (
            "stripe-1",
            "Engineering Manager - Internal Systems Automations Platform",
            "Bengaluru",
            "Full-time",
        ),
    ]
    for eid, title, loc, emp in non_interns:
        assert evaluate_internship_eligibility(title, employment_type=emp).is_internship is False


def test_cs_product_and_quant_india_interns_are_retained():
    positive = [
        ("p1", "Software Engineer Intern", "Bengaluru, India"),
        ("p2", "Product Management Intern", "Bangalore"),
        ("p3", "Quant Research Intern", "Mumbai, India"),
        ("p4", "AI/ML Intern", "Hyderabad, India"),
    ]
    for eid, title, loc in positive:
        raw = _raw(eid, title, loc)
        item = normalize_posting(raw)
        screen.locate(item)
        assert item.eligibility_status == "eligible"
        assert (
            evaluate_internship_eligibility(title, employment_type="Intern").is_internship is True
        )
        assert screen.role(item, None, []) is not None


def test_ambiguous_locations_stay_needs_review():
    # Observed in Cloudflare ('In-Office', 'Hybrid') and remote listings without country
    for eid, title, loc in [
        ("cf-1", "Product Manager Intern (2027) - Austin, TX", "In-Office"),
        ("cf-2", "Intern Program Manager (12 month contract)", "Hybrid"),
        ("rem-1", "ML Intern", "Remote"),
    ]:
        item = normalize_posting(_raw(eid, title, loc))
        screen.locate(item)
        assert item.eligibility_status == "needs_review"


def test_same_title_different_posting_ids_same_board_behavior():
    # Reproduces Rubrik live observation: ('rubrik', 'Product Management Intern')
    # had two distinct Greenhouse posting IDs: 8345283 and 8506024 in Bangalore.
    p1 = normalize_posting(
        _raw(
            "8345283", "Product Management Intern", "Bangalore", company="Rubrik", board_id="rubrik"
        )
    )
    p2 = normalize_posting(
        _raw(
            "8506024", "Product Management Intern", "Bangalore", company="Rubrik", board_id="rubrik"
        )
    )
    merged, created, _updated, deduped = deduplicate_opportunities([], [p1, p2])
    # Both distinct external_ids and apply_urls on the same board must remain distinct.
    assert len(merged) == 2
    assert created == 2
    assert deduped == 0
    repeated, created, _, _ = deduplicate_opportunities(merged, [p2, p1])
    assert created == 0
    assert {item.external_id for item in repeated} == {"8345283", "8506024"}
    assert len(repeated) == 2


def test_known_foreign_locations_skip_manual_review():
    for loc in (
        "Doha, Qatar",
        "Honolulu, HI",
        "Denver, CO",
        "Seoul, South Korea",
        "Bucharest",
        "Dublin",
        "Porto, PT",
        "Lisbon",
        "Boulder, CO",
        "Hilo, HI",
    ):
        item = normalize_posting(_raw("foreign", "Software Engineer Intern", loc))
        screen.locate(item)
        assert item.eligibility_status == "ineligible", loc


def test_remote_timezone_and_explicit_india_options():
    for loc, expected in [
        ("Remote (PT hours)", "needs_review"),
        ("Remote, PT", "needs_review"),
        ("Dublin or Bengaluru, India", "eligible"),
        ("Dublin / Bangalore", "needs_review"),
    ]:
        item = normalize_posting(_raw("remote", "ML Intern", loc))
        screen.locate(item)
        assert item.eligibility_status == expected, loc
