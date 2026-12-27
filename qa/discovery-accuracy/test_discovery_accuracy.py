"""Regression tests for discovery accuracy and India eligibility audit."""

from __future__ import annotations

import sys
from pathlib import Path

QA_DIR = Path(__file__).resolve().parent
BACKEND_ROOT = QA_DIR.parents[1] / "backend"
for p in (str(QA_DIR), str(BACKEND_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.discovery.eligibility import evaluate_india_eligibility
from app.discovery.filters import classify_role_category, is_internship_posting
from app.discovery.normalizer import normalize_posting

from diagnose import audit_postings
from fixtures import build_synthetic_regression_suite


def test_diagnostic_harness_reports_all_stages():
    cases = build_synthetic_regression_suite()
    report = audit_postings({"synthetic/qa": [c.posting for c in cases]})

    assert report["total_fetched"] == len(cases)
    assert report["total_normalized"] == len(cases)
    assert report["total_expired_removed"] == 1
    assert report["final_eligible_count"] >= 14
    assert "synthetic/qa" in report["per_source"]
    assert "eligibility_needs_review" in report["rejection_reasons"]


def test_regression_suite_verifies_supported_cases_and_documents_known_gaps():
    cases = build_synthetic_regression_suite()
    gaps_observed: list[str] = []

    for case in cases:
        norm = normalize_posting(case.posting)
        is_intern = is_internship_posting(
            case.posting.title, case.posting.employment_type, case.posting.description
        )
        cat = classify_role_category(norm)
        elig_status, _, _ = evaluate_india_eligibility(norm)

        if case.known_production_gap:
            gaps_observed.append(case.case_id)
            continue

        assert is_intern is case.expected_is_internship, case.case_id
        if case.expected_has_role:
            assert cat is not None, case.case_id
        if case.expected_eligibility is not None:
            assert elig_status == case.expected_eligibility, case.case_id

    assert set(gaps_observed) == {
        "india_in_code_only",
        "ai_ml_slash_variant",
        "management_trainee_non_intern",
    }
