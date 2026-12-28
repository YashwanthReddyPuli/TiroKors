"""India eligibility evaluation for internship opportunities.

Never assumes that every remote internship accepts Indian applicants.
"""

from __future__ import annotations

import re

from app.discovery.schemas import EligibilityStatus, NormalizedOpportunity

_INDIA_LOCATION_RE = re.compile(
    r"(?i)\b("
    r"india|bengaluru|bangalore|hyderabad|pune|mumbai|delhi|new\s+delhi|ncr|"
    r"gurgaon|gurugram|noida|chennai|kolkata|ahmedabad|kochi|jaipur|indore|"
    r"chandigarh|coimbatore|thiruvananthapuram|bhubaneswar|nagpur|surat|"
    r"remote\s*[-–(/]?\s*india|india\s*[-–)/]?\s*remote|anywhere\s+in\s+india"
    r")\b"
)

_NON_INDIA_LOCATION_RE = re.compile(
    r"(?i)\b("
    r"united\s+states|u\.s\.a?\.?|usa|uk|united\s+kingdom|canada|germany|france|"
    r"singapore|australia|netherlands|ireland|switzerland|japan|brazil|mexico|"
    r"san\s+francisco|new\s+york|seattle|austin|boston|london|berlin|paris|toronto|"
    r"emea|north\s+america|latam|europe\s+only|us\s+only|uk\s+only|eu\s+only"
    r")\b"
)

_BROAD_ELIGIBLE_RE = re.compile(r"(?i)\b(apac|asia[\s-]pacific|global|worldwide)\b")


def evaluate_india_eligibility(
    opportunity: NormalizedOpportunity,
) -> tuple[EligibilityStatus, str, str | None]:
    """Evaluate India eligibility and return (status, reason, country_code)."""
    location_text = (opportunity.location or "").strip()
    combined = f"{location_text}\n{opportunity.title}".strip()

    has_india = bool(_INDIA_LOCATION_RE.search(combined))
    has_non_india = bool(_NON_INDIA_LOCATION_RE.search(location_text))

    if has_india:
        return (
            "eligible",
            f"Explicitly lists India location ({location_text or opportunity.title}).",
            "IN",
        )

    if has_non_india:
        if _BROAD_ELIGIBLE_RE.search(location_text) and opportunity.work_mode == "remote":
            return (
                "needs_review",
                f"Lists broad region alongside non-India location ({location_text}); verify India eligibility.",
                None,
            )
        return (
            "ineligible",
            f"Location restricts or targets outside India ({location_text}).",
            None,
        )

    if opportunity.work_mode == "remote":
        if _BROAD_ELIGIBLE_RE.search(location_text):
            return (
                "eligible",
                f"Remote role explicitly open to {location_text}.",
                None,
            )
        return (
            "needs_review",
            "Remote role without explicit India eligibility; requires manual verification.",
            None,
        )

    if not location_text:
        return (
            "needs_review",
            "Location not specified by source; requires manual verification.",
            None,
        )

    return (
        "needs_review",
        f"Unrecognized location '{location_text}'; requires manual verification.",
        None,
    )
