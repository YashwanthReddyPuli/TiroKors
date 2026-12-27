"""Explainable quality evaluation pipeline preserving needs_review separately."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app.discovery.normalizer import normalize_posting
from app.discovery.quality.compensation import NormalizedCompensation, normalize_compensation
from app.discovery.quality.internship import (
    InternshipEligibilityResult,
    evaluate_internship_eligibility,
)
from app.discovery.quality.location import NormalizedLocation, normalize_location_and_eligibility
from app.discovery.quality.roles import classify_role_with_reason
from app.discovery.schemas import NormalizedOpportunity, RawPosting


class FilterDecision(BaseModel):
    stage: Literal["internship", "role", "location_eligibility", "deadline"]
    decision: Literal["kept", "rejected", "needs_review"]
    reason: str


class EvaluatedOpportunity(BaseModel):
    opportunity: NormalizedOpportunity
    location_info: NormalizedLocation
    internship_info: InternshipEligibilityResult
    compensation_info: NormalizedCompensation
    final_bucket: Literal["eligible", "needs_review", "rejected"]
    decisions: list[FilterDecision]


def evaluate_raw_posting(
    raw: RawPosting,
    *,
    include_software_engineering: bool = False,
    excluded_keywords: list[str] | None = None,
) -> EvaluatedOpportunity:
    """Evaluate a raw posting with full stage-by-stage explainability."""
    norm = normalize_posting(raw)
    decisions: list[FilterDecision] = []

    intern_info = evaluate_internship_eligibility(
        raw.title,
        employment_type=raw.employment_type,
        description=norm.description,
        deadline=raw.deadline,
    )
    if intern_info.is_expired:
        norm.listing_status = "expired"
        decisions.append(
            FilterDecision(stage="deadline", decision="rejected", reason="Listing deadline expired.")
        )
        return EvaluatedOpportunity(
            opportunity=norm,
            location_info=normalize_location_and_eligibility(
                raw.location,
                title=raw.title,
                work_mode_hint=raw.work_mode_hint,
                is_remote_hint=raw.is_remote_hint,
            ),
            internship_info=intern_info,
            compensation_info=normalize_compensation(norm.description),
            final_bucket="rejected",
            decisions=decisions,
        )

    if not intern_info.is_internship:
        decisions.append(
            FilterDecision(stage="internship", decision="rejected", reason=intern_info.reason)
        )
        return EvaluatedOpportunity(
            opportunity=norm,
            location_info=normalize_location_and_eligibility(
                raw.location,
                title=raw.title,
                work_mode_hint=raw.work_mode_hint,
                is_remote_hint=raw.is_remote_hint,
            ),
            internship_info=intern_info,
            compensation_info=normalize_compensation(norm.description),
            final_bucket="rejected",
            decisions=decisions,
        )
    decisions.append(FilterDecision(stage="internship", decision="kept", reason=intern_info.reason))

    role_cat, role_reason = classify_role_with_reason(
        raw.title,
        norm.description,
        include_software_engineering=include_software_engineering,
        excluded_keywords=excluded_keywords,
    )
    if role_cat is None:
        decisions.append(FilterDecision(stage="role", decision="rejected", reason=role_reason))
        return EvaluatedOpportunity(
            opportunity=norm,
            location_info=normalize_location_and_eligibility(
                raw.location,
                title=raw.title,
                work_mode_hint=raw.work_mode_hint,
                is_remote_hint=raw.is_remote_hint,
            ),
            internship_info=intern_info,
            compensation_info=normalize_compensation(norm.description),
            final_bucket="rejected",
            decisions=decisions,
        )
    norm.role_category = role_cat
    decisions.append(FilterDecision(stage="role", decision="kept", reason=role_reason))

    loc_info = normalize_location_and_eligibility(
        raw.location,
        title=raw.title,
        work_mode_hint=raw.work_mode_hint,
        is_remote_hint=raw.is_remote_hint,
    )
    norm.country_code = loc_info.country_code
    norm.work_mode = loc_info.work_mode
    norm.eligibility_status = loc_info.eligibility_status
    norm.eligibility_reason = loc_info.eligibility_reason

    comp_info = normalize_compensation(norm.description)
    if comp_info.stipend_min is not None:
        norm.stipend_min = comp_info.stipend_min
        norm.stipend_max = comp_info.stipend_max
        norm.currency = comp_info.currency
        norm.stipend_period = comp_info.period

    if loc_info.eligibility_status == "eligible":
        decisions.append(
            FilterDecision(
                stage="location_eligibility", decision="kept", reason=loc_info.eligibility_reason
            )
        )
        bucket: Literal["eligible", "needs_review", "rejected"] = "eligible"
    elif loc_info.eligibility_status == "needs_review":
        decisions.append(
            FilterDecision(
                stage="location_eligibility",
                decision="needs_review",
                reason=loc_info.eligibility_reason,
            )
        )
        bucket = "needs_review"
    else:
        decisions.append(
            FilterDecision(
                stage="location_eligibility",
                decision="rejected",
                reason=loc_info.eligibility_reason,
            )
        )
        bucket = "rejected"

    return EvaluatedOpportunity(
        opportunity=norm,
        location_info=loc_info,
        internship_info=intern_info,
        compensation_info=comp_info,
        final_bucket=bucket,
        decisions=decisions,
    )
