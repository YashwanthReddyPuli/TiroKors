"""Compensation normalization distinguishing unpaid vs undisclosed and preserving raw text."""

from __future__ import annotations

import re

from pydantic import BaseModel

_INR_RANGE_RE = re.compile(
    r"(?i)(?:₹|INR|Rs\.?)\s*(\d[\d,.]*)\s*(k|lpa)?\s*(?:-|to|–)\s*(?:₹|INR|Rs\.?)?\s*(\d[\d,.]*)\s*(k|lpa)?\s*(?:/\s*(month|mo|year|yr|annum)|per\s+(month|year|annum))?"
)
_INR_SINGLE_RE = re.compile(
    r"(?i)(?:₹|INR|Rs\.?)\s*(\d[\d,.]*)\s*(k|lpa)?\s*(?:/\s*(month|mo|year|yr|annum)|per\s+(month|year|annum))?"
)
_USD_RANGE_RE = re.compile(
    r"(?i)(?:USD|\$)\s*(\d[\d,.]*)\s*(k)?\s*(?:-|to|–)\s*(?:USD|\$)?\s*(\d[\d,.]*)\s*(k)?\s*(?:/\s*(month|mo|year|yr|hr|hour)|per\s+(month|year|hour))?"
)
_UNPAID_RE = re.compile(r"(?i)\b(unpaid|no\s+stipend|without\s+stipend|zero\s+stipend)\b")


class NormalizedCompensation(BaseModel):
    stipend_min: int | None = None
    stipend_max: int | None = None
    currency: str | None = None
    period: str | None = None
    is_unpaid: bool | None = None
    original_compensation_text: str | None = None


def _scale(num_str: str, suffix: str | None) -> tuple[int, str | None]:
    val = float(num_str.replace(",", ""))
    suf = (suffix or "").lower()
    if suf == "k":
        return int(round(val * 1000)), None
    if suf == "lpa":
        return int(round(val * 100000)), "year"
    return int(round(val)), None


def _norm_period(p1: str | None, p2: str | None, fallback: str | None = None) -> str | None:
    raw = (p1 or p2 or "").lower()
    if raw in ("month", "mo"):
        return "month"
    if raw in ("year", "yr", "annum"):
        return "year"
    if raw in ("hr", "hour"):
        return "hour"
    return fallback


def normalize_compensation(text: str | None) -> NormalizedCompensation:
    if not text or not text.strip():
        return NormalizedCompensation()

    inr_range = _INR_RANGE_RE.search(text)
    if inr_range:
        v1, p_suf1 = _scale(inr_range.group(1), inr_range.group(2))
        v2, p_suf2 = _scale(inr_range.group(3), inr_range.group(4))
        period = _norm_period(inr_range.group(5), inr_range.group(6), p_suf1 or p_suf2)
        return NormalizedCompensation(
            stipend_min=min(v1, v2),
            stipend_max=max(v1, v2),
            currency="INR",
            period=period,
            is_unpaid=False,
            original_compensation_text=inr_range.group(0).strip(),
        )

    inr_single = _INR_SINGLE_RE.search(text)
    if inr_single:
        v1, p_suf = _scale(inr_single.group(1), inr_single.group(2))
        period = _norm_period(inr_single.group(3), inr_single.group(4), p_suf)
        return NormalizedCompensation(
            stipend_min=v1,
            stipend_max=v1,
            currency="INR",
            period=period,
            is_unpaid=False,
            original_compensation_text=inr_single.group(0).strip(),
        )

    usd_range = _USD_RANGE_RE.search(text)
    if usd_range:
        v1, _ = _scale(usd_range.group(1), usd_range.group(2))
        v2, _ = _scale(usd_range.group(3), usd_range.group(4))
        period = _norm_period(usd_range.group(5), usd_range.group(6))
        return NormalizedCompensation(
            stipend_min=min(v1, v2),
            stipend_max=max(v1, v2),
            currency="USD",
            period=period,
            is_unpaid=False,
            original_compensation_text=usd_range.group(0).strip(),
        )

    unpaid = _UNPAID_RE.search(text)
    if unpaid:
        return NormalizedCompensation(
            stipend_min=0,
            stipend_max=0,
            currency=None,
            period=None,
            is_unpaid=True,
            original_compensation_text=unpaid.group(0).strip(),
        )

    return NormalizedCompensation()
