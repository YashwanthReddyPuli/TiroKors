"""Opportunity normalization, HTML sanitization, stipend & skill extraction."""

from __future__ import annotations

import html
import re
from datetime import UTC, datetime

from app.discovery.academic import deadline_utc
from app.discovery.schemas import NormalizedOpportunity, RawPosting, WorkMode
from app.skill_terms import ADDITIONAL_SKILLS, mentions

_TAG_RE = re.compile(r"<[^>]+>")
_BLOCK_BREAK_RE = re.compile(r"(?i)<(?:br\s*/?|/p|/div|/li|/h[1-6])>")
_WHITESPACE_RE = re.compile(r"[ \t]+")
_NEWLINES_RE = re.compile(r"\n{3,}")

_INR_RANGE_RE = re.compile(
    r"(?i)(?:₹|INR|Rs\.?)\s*(\d[\d,]*)(?:\s*(k))?\s*(?:-|to|–)\s*(?:₹|INR|Rs\.?)?\s*(\d[\d,]*)(?:\s*(k))?\s*(?:/\s*(month|mo|week|wk|year|yr)|per\s+(month|week|year))?"
)
_INR_SINGLE_RE = re.compile(
    r"(?i)(?:₹|INR|Rs\.?)\s*(\d[\d,]*)(?:\s*(k))?\s*(?:/\s*(month|mo|week|wk|year|yr)|per\s+(month|week|year))?"
)
_DURATION_RE = re.compile(r"(?i)\b(\d{1,2})\s*(?:-|to\s*\d{1,2}\s*)?(months?|weeks?)\b")

DEFAULT_SKILL_VOCAB: tuple[str, ...] = (
    "Python",
    "PyTorch",
    "TensorFlow",
    "JAX",
    "Scikit-learn",
    "SQL",
    "PostgreSQL",
    "Pandas",
    "NumPy",
    "LangChain",
    "LangGraph",
    "LlamaIndex",
    "Hugging Face",
    "Transformers",
    "RAG",
    "LLM",
    "OpenAI",
    "Gemini",
    "FastAPI",
    "Docker",
    "Kubernetes",
    "AWS",
    "GCP",
    "Azure",
    "Spark",
    "Airflow",
    "dbt",
    "Kafka",
    "Computer Vision",
    "OpenCV",
    "NLP",
    "MLOps",
    "Git",
    "TypeScript",
    "React",
    *ADDITIONAL_SKILLS,
)


def sanitize_html_text(raw: str | None) -> str | None:
    """Strip HTML tags and decode entities from untrusted posting descriptions."""
    if not raw or not raw.strip():
        return None
    text = html.unescape(raw)
    text = _BLOCK_BREAK_RE.sub("\n", text)
    text = _TAG_RE.sub(" ", text)
    lines = [_WHITESPACE_RE.sub(" ", line).strip() for line in text.splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    cleaned = _NEWLINES_RE.sub("\n\n", cleaned).strip()
    return cleaned or None


def classify_work_mode(
    work_mode_hint: str | None,
    is_remote_hint: bool | None,
    location: str | None,
    title: str,
) -> WorkMode:
    """Classify work mode strictly from explicit signals; default to 'unknown'."""
    hint = (work_mode_hint or "").lower().strip()
    place = (location or "").lower()
    combined = f"{hint} {place} {title.lower()}"
    if re.search(r"\bhybrid\b(?! cloud)", combined):
        return "hybrid"
    if hint in {"onsite", "on-site", "in-office", "on site"}:
        return "onsite"
    if is_remote_hint or re.search(r"\b(?:remote|wfh|work from home|work from anywhere)\b", combined):
        return "remote"
    if hint in {"online", "virtual", "distributed"} or re.search(
        r"\b(?:online|virtual)\b", place
    ) or re.search(r"\b(?:online|virtual) intern(?:ship)?\b|[(](?:online|virtual)[)]", title.lower()):
        return "remote"
    if re.search(r"\b(?:on[ -]?site|in[ -]office|work from office|wfo)\b", combined):
        return "onsite"
    return "unknown"


def _normalize_amount(digits: str, k_suffix: str | None) -> int:
    value = int(digits.replace(",", ""))
    if k_suffix and k_suffix.lower() == "k":
        value *= 1000
    return value


def _normalize_period(p1: str | None, p2: str | None) -> str | None:
    raw = (p1 or p2 or "").lower()
    if raw in ("month", "mo"):
        return "month"
    if raw in ("week", "wk"):
        return "week"
    if raw in ("year", "yr"):
        return "year"
    return None


def extract_inr_stipend(
    text: str | None,
) -> tuple[int | None, int | None, str | None, str | None]:
    """Extract explicit INR stipend range and period; unknown remains None."""
    if not text:
        return None, None, None, None
    match = _INR_RANGE_RE.search(text)
    if match:
        low = _normalize_amount(match.group(1), match.group(2))
        high = _normalize_amount(match.group(3), match.group(4))
        period = _normalize_period(match.group(5), match.group(6))
        return min(low, high), max(low, high), "INR", period
    single = _INR_SINGLE_RE.search(text)
    if single:
        amount = _normalize_amount(single.group(1), single.group(2))
        period = _normalize_period(single.group(3), single.group(4))
        return amount, amount, "INR", period
    return None, None, None, None


def extract_duration(text: str | None) -> str | None:
    """Extract explicit internship duration if stated."""
    if not text:
        return None
    match = _DURATION_RE.search(text)
    if not match:
        return None
    return f"{match.group(1)} {match.group(2).lower()}"


def extract_skills(text: str | None, vocab: tuple[str, ...] = DEFAULT_SKILL_VOCAB) -> list[str]:
    """Extract mentioned technical skills using word-boundary matching."""
    if not text:
        return []
    return [skill for skill in vocab if mentions(text, skill)]


def normalize_posting(raw: RawPosting, now: datetime | None = None) -> NormalizedOpportunity:
    """Convert a RawPosting into a NormalizedOpportunity without fabricating missing fields."""
    current_time = now or datetime.now(UTC)
    description = sanitize_html_text(raw.description)
    work_mode = classify_work_mode(
        raw.work_mode_hint, raw.is_remote_hint, raw.location, raw.title
    )

    meta_min = raw.raw_metadata.get("stipend_min")
    meta_max = raw.raw_metadata.get("stipend_max")
    meta_curr = raw.raw_metadata.get("currency")
    meta_period = raw.raw_metadata.get("stipend_period")

    if isinstance(meta_min, int) or isinstance(meta_max, int):
        stipend_min = meta_min if isinstance(meta_min, int) else meta_max
        stipend_max = meta_max if isinstance(meta_max, int) else meta_min
        currency = str(meta_curr) if isinstance(meta_curr, str) and meta_curr else "INR"
        stipend_period = str(meta_period) if isinstance(meta_period, str) else None
    elif raw.source_provider == "aicte":
        stipend_min = stipend_max = currency = stipend_period = None
    else:
        stipend_min, stipend_max, currency, stipend_period = extract_inr_stipend(description)

    duration = extract_duration(description)
    skills = extract_skills(f"{raw.title}\n{description or ''}")

    listing_status = "active"
    if raw.deadline and deadline_utc(raw.deadline) < current_time:
        listing_status = "expired"

    return NormalizedOpportunity(
        external_id=raw.external_id,
        title=raw.title.strip(),
        company=raw.company.strip(),
        company_domain=raw.company_domain,
        location=raw.location.strip() if raw.location else None,
        country_code=None,
        work_mode=work_mode,
        employment_type=raw.employment_type,
        internship_duration=duration,
        stipend_min=stipend_min,
        stipend_max=stipend_max,
        currency=currency,
        stipend_period=stipend_period,
        description=description,
        required_skills=skills,
        preferred_skills=[],
        apply_url=raw.apply_url,
        source_url=raw.source_url,
        source_name=raw.source_name,
        source_provider=raw.source_provider,
        source_key=raw.source_key,
        posted_at=raw.posted_at,
        deadline=deadline_utc(raw.deadline),
        academic_requirements=raw.academic_requirements,
        host_type=raw.host_type,
        first_seen_at=current_time,
        last_seen_at=current_time,
        listing_status=listing_status,
        provenance=[
            {
                "provider": raw.source_provider,
                "source_key": raw.source_key,
                "external_id": raw.external_id,
                "source_url": raw.source_url,
            }
        ],
    )
