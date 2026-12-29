"""Conservative, local academic eligibility and urgency evaluation."""

from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

HostType = Literal["government", "public_sector", "academic", "private", "nonprofit", "unknown"]
AcademicStatus = Literal["eligible", "ineligible", "needs_review"]


class AcademicProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    degree: str = Field("", max_length=100)
    branch: str = Field("", max_length=100)
    graduation_year: int | None = Field(None, ge=1900, le=2100)
    semester: int | None = Field(None, ge=1, le=20)
    cgpa: float | None = Field(None, ge=0, le=10)
    available_months: int | None = Field(None, ge=1, le=60)


class AcademicRequirements(BaseModel):
    model_config = ConfigDict(extra="forbid")
    degrees: list[str] = Field(default_factory=list, max_length=50)
    branches: list[str] = Field(default_factory=list, max_length=100)
    graduation_years: list[int] = Field(default_factory=list, max_length=30)
    semesters: list[int] = Field(default_factory=list, max_length=20)
    min_cgpa: float | None = Field(None, ge=0, le=10)
    minimum_months: int | None = Field(None, ge=1, le=60)
    # True only when the source explicitly enumerates all academic criteria.
    complete: bool = False
    evidence: str = Field("", max_length=5000)


def _canonical(value):
    key = "".join(c for c in value.casefold() if c.isalnum())
    return {
        "bacheloroftechnology": "btech",
        "bachelorofengineering": "be",
        "cse": "computerscience",
        "computerscienceandengineering": "computerscience",
        "cs": "computerscience",
        "it": "informationtechnology",
    }.get(key, key)


def assess(requirements, profile):
    """Unknown data remains reviewable; explicit mismatches are independent of CV score."""
    if not requirements:
        return "needs_review", ["No structured academic criteria published."]
    checks = (
        ("Degree", profile.degree, requirements.degrees),
        ("Branch", profile.branch, requirements.branches),
        ("Graduation year", profile.graduation_year, requirements.graduation_years),
        ("Semester", profile.semester, requirements.semesters),
    )
    misses, unknown = [], []
    for label, value, allowed in checks:
        if not allowed:
            continue
        if value is None or value == "":
            unknown.append(f"{label} not configured")
        elif not any(_canonical(str(x)) == _canonical(str(value)) for x in allowed):
            misses.append(f"{label} does not meet the listed criteria")
    for label, actual, minimum in (
        ("CGPA", profile.cgpa, requirements.min_cgpa),
        ("Available months", profile.available_months, requirements.minimum_months),
    ):
        if minimum is None:
            continue
        if actual is None:
            unknown.append(f"{label} not configured")
        elif actual < minimum:
            misses.append(f"{label} below minimum")
    if misses:
        return "ineligible", misses
    if unknown or not requirements.complete:
        return "needs_review", unknown or ["Additional criteria require review."]
    return "eligible", ["Matches the published academic criteria."]


def deadline_utc(value):
    # Existing imports may supply a naive timestamp, interpreted as UTC.
    return value.replace(tzinfo=UTC) if value and value.tzinfo is None else value


def urgency_key(item, now):
    deadline = deadline_utc(item.deadline)
    # Ended listings last; imminent deadlines first, followed by best match.
    bucket = (
        3
        if deadline and deadline < now
        else 0
        if deadline and deadline <= now + timedelta(days=3)
        else 1
        if deadline and deadline <= now + timedelta(days=7)
        else 2
    )
    return (
        bucket,
        -(item.best_match or {}).get("score", -1),
        deadline or datetime.max.replace(tzinfo=UTC),
    )
