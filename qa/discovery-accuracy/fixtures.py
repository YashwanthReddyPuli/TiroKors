"""Synthetic regression fixtures covering India eligibility, title, and role edge cases."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.discovery.schemas import EligibilityStatus, RawPosting


@dataclass(frozen=True)
class RegressionCase:
    case_id: str
    description: str
    posting: RawPosting
    expected_is_internship: bool
    expected_has_role: bool
    expected_eligibility: EligibilityStatus | None
    known_production_gap: str | None = None


def _raw(
    ext_id: str,
    title: str,
    location: str | None,
    *,
    desc: str = "Work on Python and machine learning systems.",
    work_mode_hint: str | None = None,
    employment_type: str | None = "Intern",
    deadline: datetime | None = None,
) -> RawPosting:
    return RawPosting(
        external_id=ext_id,
        title=title,
        company="Synthetic QA Org",
        location=location,
        work_mode_hint=work_mode_hint,
        employment_type=employment_type,
        description=desc,
        apply_url=f"https://boards.greenhouse.io/qa/jobs/{ext_id}",
        source_name="Synthetic QA",
        source_provider="greenhouse",
        source_key="qa",
        deadline=deadline,
    )


def build_synthetic_regression_suite() -> list[RegressionCase]:
    past = datetime.now(UTC) - timedelta(days=3)
    return [
        RegressionCase(
            "india_country",
            "Explicit India country",
            _raw("r1", "ML Intern", "India"),
            True,
            True,
            "eligible",
        ),
        RegressionCase(
            "india_ind_code",
            "ISO-3 IND country token",
            _raw("r2", "ML Intern", "Bengaluru, IND"),
            True,
            True,
            "eligible",
        ),
        RegressionCase(
            "india_in_code_only",
            "ISO-2 IN country code without city",
            _raw("r3", "Data Science Intern", "IN"),
            True,
            True,
            "eligible",
            known_production_gap="eligibility.py _INDIA_LOCATION_RE lacks standalone \\bIN\\b / \\bIND\\b token.",
        ),
        RegressionCase(
            "bengaluru_and_bangalore",
            "Bangalore spelling variant",
            _raw("r4", "AI Intern", "Bangalore"),
            True,
            True,
            "eligible",
        ),
        RegressionCase(
            "hyderabad",
            "Hyderabad city",
            _raw("r5", "Data Analytics Intern", "Hyderabad"),
            True,
            True,
            "eligible",
        ),
        RegressionCase(
            "chennai",
            "Chennai city",
            _raw("r6", "AI Engineering Intern", "Chennai"),
            True,
            True,
            "eligible",
        ),
        RegressionCase(
            "pune",
            "Pune city",
            _raw("r7", "Deep Learning Intern", "Pune"),
            True,
            True,
            "eligible",
        ),
        RegressionCase(
            "mumbai",
            "Mumbai city",
            _raw("r8", "Data Science Intern", "Mumbai"),
            True,
            True,
            "eligible",
        ),
        RegressionCase(
            "delhi_ncr",
            "Delhi NCR",
            _raw("r9", "NLP Intern", "Delhi NCR"),
            True,
            True,
            "eligible",
        ),
        RegressionCase(
            "gurugram_gurgaon",
            "Gurugram / Gurgaon",
            _raw("r10", "Computer Vision Intern", "Gurugram"),
            True,
            True,
            "eligible",
        ),
        RegressionCase(
            "noida",
            "Noida",
            _raw("r11", "MLOps Intern", "Noida"),
            True,
            True,
            "eligible",
        ),
        RegressionCase(
            "multi_location_with_india",
            "Multi-location listing including Bengaluru",
            _raw("r12", "Generative AI Intern", "San Francisco, CA; Bengaluru, India"),
            True,
            True,
            "eligible",
        ),
        RegressionCase(
            "remote_india",
            "Remote India",
            _raw("r13", "Agentic AI Intern", "Remote - India", work_mode_hint="remote"),
            True,
            True,
            "eligible",
        ),
        RegressionCase(
            "worldwide_remote",
            "Worldwide remote",
            _raw("r14", "LLM Intern", "Remote - Worldwide", work_mode_hint="remote"),
            True,
            True,
            "eligible",
        ),
        RegressionCase(
            "apac_remote_with_india",
            "APAC remote explicitly accepting India",
            _raw("r15", "Applied AI Intern", "Remote - APAC (India eligible)", work_mode_hint="remote"),
            True,
            True,
            "eligible",
        ),
        RegressionCase(
            "ambiguous_remote",
            "Remote without country must stay needs_review",
            _raw("r16", "ML Intern", "Remote", work_mode_hint="remote"),
            True,
            True,
            "needs_review",
        ),
        RegressionCase(
            "missing_country",
            "Missing location must stay needs_review",
            _raw("r17", "ML Intern", None, work_mode_hint="unknown"),
            True,
            True,
            "needs_review",
        ),
        RegressionCase(
            "ai_ml_slash_variant",
            "AI/ML Intern title variant",
            _raw("r18", "AI/ML Intern", "Bengaluru, India", desc="Build models."),
            True,
            True,
            "eligible",
            known_production_gap="filters.py DEFAULT_ROLE_CATEGORIES lacks 'ai/ml' token when description has no extra keywords.",
        ),
        RegressionCase(
            "management_trainee_non_intern",
            "Full-time Management Trainee should not be assumed internship",
            _raw(
                "r19",
                "Management Trainee - Enterprise Sales",
                "Mumbai, India",
                desc="Full-time sales rotational program.",
                employment_type="Full-time",
            ),
            False,
            False,
            None,
            known_production_gap="filters.py _INTERN_TITLE_RE matches 'trainee' unconditionally.",
        ),
        RegressionCase(
            "student_researcher",
            "Student Researcher (AI) role",
            _raw("r20", "Student Researcher - Machine Learning", "Bengaluru, India"),
            True,
            True,
            "eligible",
        ),
        RegressionCase(
            "expired_listing",
            "Expired deadline listing",
            _raw("r21", "ML Intern", "Bengaluru, India", deadline=past),
            True,
            True,
            "eligible",
        ),
    ]
