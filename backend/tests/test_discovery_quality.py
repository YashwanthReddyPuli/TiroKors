"""Labeled synthetic dataset and regression tests for TK-03/PR #26 quality fixes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.discovery.quality import (
    classify_role_with_reason,
    deduplicate_conservative,
    evaluate_internship_eligibility,
    evaluate_raw_posting,
    normalize_compensation,
    normalize_location_and_eligibility,
)
from app.discovery.schemas import RawPosting


def _posting(
    ext_id: str,
    title: str,
    location: str | None,
    *,
    desc: str = "Python and Machine Learning.",
    work_mode_hint: str | None = None,
    employment_type: str | None = "Intern",
    deadline: datetime | None = None,
    provider: str = "greenhouse",
    apply_url: str | None = None,
) -> RawPosting:
    return RawPosting(
        external_id=ext_id,
        title=title,
        company="Quality QA Corp",
        location=location,
        work_mode_hint=work_mode_hint,
        employment_type=employment_type,
        description=desc,
        apply_url=apply_url or f"https://boards.greenhouse.io/qacorp/jobs/{ext_id}",
        source_name="Quality QA",
        source_provider=provider,
        source_key="qacorp",
        deadline=deadline,
    )


def test_pr26_confirmed_classification_bugs_are_resolved():
    # 1. Standalone IN country code
    loc_in = normalize_location_and_eligibility("IN")
    assert loc_in.eligibility_status == "eligible"
    assert loc_in.country_code == "IN"

    # Lowercase preposition 'in' must NOT falsely match India
    loc_prep = normalize_location_and_eligibility("Work in progress")
    assert loc_prep.eligibility_status == "needs_review"

    # 2. AI/ML slash variant
    cat, reason = classify_role_with_reason("AI/ML Intern", "Build models.")
    assert cat == "Machine Learning"
    assert "machine learning" in reason.lower()

    # 3. Non-internship Management Trainee & Account Executive boilerplate false positives
    mt = evaluate_internship_eligibility(
        "Management Trainee - Enterprise Sales",
        employment_type="Full-time",
        description="Full-time sales rotational program.",
    )
    assert mt.is_internship is False

    ae = evaluate_internship_eligibility(
        "Account Executive, Army",
        employment_type="Full-time",
        description="Enterprise sales. Note: our company also offers summer internship stipend programs.",
    )
    assert ae.is_internship is False


def test_location_aliases_states_and_needs_review_preservation():
    loc_blr = normalize_location_and_eligibility("Bangalore")
    assert loc_blr.canonical_cities == ["Bengaluru"]
    assert loc_blr.states == ["Karnataka"]
    assert loc_blr.eligibility_status == "eligible"

    loc_ggn = normalize_location_and_eligibility("Gurgaon")
    assert loc_ggn.canonical_cities == ["Gurugram"]
    assert loc_ggn.states == ["Haryana"]

    # Ambiguous remote stays needs_review (never confirmed eligible)
    loc_rem = normalize_location_and_eligibility("Remote", work_mode_hint="remote")
    assert loc_rem.eligibility_status == "needs_review"

    # US/EU cities correctly marked ineligible
    assert normalize_location_and_eligibility("Detroit, MI; Huntsville, AL").eligibility_status == "ineligible"
    assert normalize_location_and_eligibility("Belgrade, Serbia").eligibility_status == "ineligible"


def test_compensation_unpaid_vs_undisclosed_and_original_text():
    inr = normalize_compensation("Stipend: ₹ 25,000 - 40,000 / month for 6 months")
    assert (inr.stipend_min, inr.stipend_max, inr.currency, inr.period, inr.is_unpaid) == (
        25000,
        40000,
        "INR",
        "month",
        False,
    )
    assert inr.original_compensation_text is not None

    unpaid = normalize_compensation("This is an unpaid internship.")
    assert unpaid.is_unpaid is True
    assert unpaid.stipend_min == 0

    undisclosed = normalize_compensation("Competitive benefits package.")
    assert undisclosed.is_unpaid is None
    assert undisclosed.stipend_min is None


def test_conservative_deduplication_preserves_distinct_openings():
    p_blr = evaluate_raw_posting(_posting("1", "ML Intern", "Bengaluru, India")).opportunity
    p_hyd = evaluate_raw_posting(_posting("2", "ML Intern", "Hyderabad, India")).opportunity
    p_dup = evaluate_raw_posting(
        _posting(
            "lev-1",
            "ML Intern",
            "Bengaluru, India",
            provider="lever",
            apply_url="https://boards.greenhouse.io/qacorp/jobs/1?utm_source=lever",
        )
    ).opportunity

    merged, created, deduped = deduplicate_conservative([], [p_blr, p_hyd, p_dup])
    assert created == 2
    assert deduped == 1
    assert len(merged) == 2
    assert len(merged[0].provenance) == 2


def test_labeled_synthetic_dataset_accuracy_and_explainability():
    past = datetime.now(UTC) - timedelta(days=2)
    labeled: list[tuple[RawPosting, str]] = [
        (_posting("p1", "Agentic AI Intern", "Bengaluru, IND"), "eligible"),
        (_posting("p2", "AI/ML Intern", "Remote - India", work_mode_hint="remote"), "eligible"),
        (_posting("p3", "Data Analytics Intern", "Remote - Worldwide", work_mode_hint="remote"), "eligible"),
        (_posting("p4", "ML Intern", "Remote", work_mode_hint="remote"), "needs_review"),
        (_posting("p5", "NLP Intern", None, work_mode_hint="unknown"), "needs_review"),
        (_posting("p6", "Computer Vision Intern", "San Francisco, CA"), "rejected"),
        (_posting("p7", "Management Trainee - Sales", "Mumbai, India", employment_type="Full-time"), "rejected"),
        (_posting("p8", "ML Intern", "Pune, India", deadline=past), "rejected"),
        (_posting("p9", "Software Engineer Intern", "Bengaluru, India", desc="Build backend REST APIs."), "rejected"),
    ]

    correct = 0
    for raw, expected_bucket in labeled:
        res = evaluate_raw_posting(raw)
        assert len(res.decisions) >= 1
        assert all(d.reason for d in res.decisions)
        if res.final_bucket == expected_bucket:
            correct += 1

    accuracy = correct / len(labeled)
    assert accuracy == 1.0

    # Configurable Software Engineering category
    swe_res = evaluate_raw_posting(
        _posting("p9", "Software Engineer Intern", "Bengaluru, India", desc="Build backend APIs."),
        include_software_engineering=True,
    )
    assert swe_res.final_bucket == "eligible"
    assert swe_res.opportunity.role_category == "Software Engineering"
