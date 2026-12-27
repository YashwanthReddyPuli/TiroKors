"""Isolated discovery quality, normalization, and explainability package."""

from app.discovery.quality.compensation import NormalizedCompensation, normalize_compensation
from app.discovery.quality.dedupe import conservative_dedupe_key, deduplicate_conservative
from app.discovery.quality.internship import (
    InternshipEligibilityResult,
    evaluate_internship_eligibility,
)
from app.discovery.quality.location import NormalizedLocation, normalize_location_and_eligibility
from app.discovery.quality.pipeline import (
    EvaluatedOpportunity,
    FilterDecision,
    evaluate_raw_posting,
)
from app.discovery.quality.roles import classify_role_with_reason

__all__ = [
    "EvaluatedOpportunity",
    "FilterDecision",
    "InternshipEligibilityResult",
    "NormalizedCompensation",
    "NormalizedLocation",
    "classify_role_with_reason",
    "conservative_dedupe_key",
    "deduplicate_conservative",
    "evaluate_internship_eligibility",
    "evaluate_raw_posting",
    "normalize_compensation",
    "normalize_location_and_eligibility",
]
