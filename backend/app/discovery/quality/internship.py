"""Strict internship eligibility detection, graduation/experience parsing, and evidence."""

from __future__ import annotations

import re
from datetime import UTC, datetime

from pydantic import BaseModel, Field

_STRONG_INTERN_TITLE_RE = re.compile(
    r"(?i)\b(intern|internship|summer\s+analyst|co-op|coop|apprentice|student\s+researcher)\b"
)
_TRAINEE_TITLE_RE = re.compile(r"(?i)\btrainee\b")
_TECH_TRAINEE_CONTEXT_RE = re.compile(
    r"(?i)\b(ai|ml|machine\s+learning|data|software|engineering|developer|tech|graduate|summer)\b"
)
_NON_INTERN_TITLE_RE = re.compile(
    r"(?i)\b(senior|sr\.?|staff|principal|lead(?!\s+(?:generation|acquisition|management|nurturing|conversion)\b)|director|vp|head\s+of|manager|architect|account\s+executive)\b"
)
_GRAD_YEAR_RE = re.compile(r"\b(202[5-9]|2030)\b")
_STUDENT_ELIG_RE = re.compile(
    r"(?i)\b(b\.?tech|m\.?tech|b\.?e\.?|bca|mca|phd|currently\s+enrolled|pursuing\s+(?:a\s+)?(?:bachelor|master|degree)|undergraduate|graduate\s+student)\b"
)
_DURATION_RE = re.compile(r"(?i)\b(\d{1,2})\s*(?:(?:-|to|–)\s*(\d{1,2})\s*)?-?\s*(months?|weeks?)\b")
_HIGH_EXP_RE = re.compile(r"(?i)\b([3-9]|1\d)\+?\s*years?\s+(?:of\s+)?experience\b")


class InternshipEligibilityResult(BaseModel):
    is_internship: bool
    reason: str
    graduation_years: list[str] = Field(default_factory=list)
    student_eligibility: list[str] = Field(default_factory=list)
    experience_requirement: str | None = None
    duration: str | None = None
    is_expired: bool = False
    evidence: list[str] = Field(default_factory=list)


def evaluate_internship_eligibility(
    title: str,
    *,
    employment_type: str | None = None,
    description: str | None = None,
    deadline: datetime | None = None,
    now: datetime | None = None,
) -> InternshipEligibilityResult:
    current = now or datetime.now(UTC)
    is_expired = bool(deadline and deadline < current)
    desc = description or ""
    evidence: list[str] = []

    is_intern = False
    reason = "No internship title or employment_type signal."

    if _NON_INTERN_TITLE_RE.search(title) and not _STRONG_INTERN_TITLE_RE.search(title):
        return InternshipEligibilityResult(
            is_internship=False,
            reason=f"Title '{title}' indicates non-internship seniority/commercial role.",
            is_expired=is_expired,
        )

    if _STRONG_INTERN_TITLE_RE.search(title):
        is_intern = True
        reason = "Title explicitly indicates internship/co-op/student researcher role."
        evidence.append(f"title:{title}")
    elif _TRAINEE_TITLE_RE.search(title):
        if _TECH_TRAINEE_CONTEXT_RE.search(title):
            is_intern = True
            reason = "Technical/graduate trainee title matched."
            evidence.append(f"title:{title}")
        else:
            return InternshipEligibilityResult(
                is_internship=False,
                reason=f"Non-technical trainee title '{title}' excluded.",
                is_expired=is_expired,
            )
    elif employment_type and re.search(r"(?i)\bintern(?:ship)?\b", employment_type):
        is_intern = True
        reason = f"Employment type '{employment_type}' indicates internship."
        evidence.append(f"employment_type:{employment_type}")

    if not is_intern:
        return InternshipEligibilityResult(
            is_internship=False,
            reason=reason,
            is_expired=is_expired,
        )

    exp_match = _HIGH_EXP_RE.search(desc)
    exp_req = exp_match.group(0) if exp_match else None
    if exp_match and not _STRONG_INTERN_TITLE_RE.search(title):
        return InternshipEligibilityResult(
            is_internship=False,
            reason=f"Rejected due to high experience requirement ({exp_req}).",
            experience_requirement=exp_req,
            is_expired=is_expired,
        )

    grad_years = sorted(set(_GRAD_YEAR_RE.findall(f"{title}\n{desc}")))
    student_reqs = sorted({m.group(0) for m in _STUDENT_ELIG_RE.finditer(desc)})
    dur_match = _DURATION_RE.search(title) or _DURATION_RE.search(desc)
    duration = None
    if dur_match:
        start, end, unit = dur_match.groups()
        duration = f"{start}{'-'+end if end else ''} {unit.lower()}"

    return InternshipEligibilityResult(
        is_internship=True,
        reason=reason,
        graduation_years=grad_years,
        student_eligibility=student_reqs,
        experience_requirement=exp_req,
        duration=duration,
        is_expired=is_expired,
        evidence=evidence,
    )
