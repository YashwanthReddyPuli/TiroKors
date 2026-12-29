"""Canonical URL normalization and cross-source opportunity deduplication."""

from __future__ import annotations

import re
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from app.discovery.schemas import NormalizedOpportunity

_TRACKING_PARAMS = frozenset(
    {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "ref", "source"}
)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def canonicalize_url(url: str | None) -> str | None:
    """Normalize a job/apply URL by stripping tracking params and trailing slashes."""
    if not url or not url.strip():
        return None
    parsed = urlparse(url.strip())
    if not parsed.scheme or not parsed.netloc:
        return None
    filtered_query = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in _TRACKING_PARAMS
    ]
    clean_path = parsed.path.rstrip("/") or "/"
    return urlunparse(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            clean_path,
            "",
            urlencode(sorted(filtered_query)),
            "",
        )
    )


def _norm_token(value: str | None) -> str:
    if not value:
        return ""
    return _NON_ALNUM_RE.sub(" ", value.lower()).strip()


def compute_dedupe_key(opp: NormalizedOpportunity) -> str:
    """Compute a deterministic cross-source deduplication fingerprint."""
    company = _norm_token(opp.company)
    title = _norm_token(opp.title)
    loc = _norm_token(opp.location) or opp.work_mode
    return f"{company}::{title}::{loc}"


def deduplicate_opportunities(
    existing: list[NormalizedOpportunity],
    incoming: list[NormalizedOpportunity],
) -> tuple[list[NormalizedOpportunity], int, int, int]:
    """Merge incoming opportunities into existing list without creating duplicates.

    Returns (merged_list, created_count, updated_count, deduplicated_count).
    """
    from app.discovery.quality.dedupe import conservative_dedupe_key

    by_source_ext: dict[tuple[str, str, str], int] = {}
    by_url: dict[str, int] = {}
    by_fingerprint: dict[str, int] = {}

    merged = [item.model_copy(deep=True) for item in existing]

    for idx, item in enumerate(merged):
        by_source_ext[(item.source_provider, item.source_key, item.external_id)] = idx
        for prov in item.provenance:
            by_source_ext[(prov["provider"], prov["source_key"], prov["external_id"])] = idx
        canon_url = canonicalize_url(item.apply_url)
        if canon_url:
            by_url[canon_url] = idx
        if key := conservative_dedupe_key(item):
            by_fingerprint[key] = idx

    created = 0
    updated = 0
    deduplicated = 0

    for item in incoming:
        src_key = (item.source_provider, item.source_key, item.external_id)
        canon_url = canonicalize_url(item.apply_url)
        fp = conservative_dedupe_key(item)

        match_idx = by_source_ext.get(src_key)
        if match_idx is None and canon_url:
            match_idx = by_url.get(canon_url)
        if match_idx is None and fp and fp in by_fingerprint:
            candidate = merged[by_fingerprint[fp]]
            # Identical titles at one employer can represent different requisitions.
            same_board = (candidate.source_provider, candidate.source_key) == src_key[:2]
            competing_links = canon_url and canonicalize_url(candidate.apply_url)
            if not same_board and not competing_links:
                match_idx = by_fingerprint[fp]

        if match_idx is not None:
            target = merged[match_idx]
            item.id = target.id
            if target.source_provider == "gmail" and item.source_provider not in (
                "gmail",
                "manual",
            ):
                target = item.model_copy(
                    update={
                        "first_seen_at": target.first_seen_at,
                        "listing_status": target.listing_status,
                        "provenance": list(target.provenance),
                    }
                )
                merged[match_idx] = target
            by_source_ext[src_key] = match_idx
            target.last_seen_at = item.last_seen_at or target.last_seen_at
            # An updated post can correct an old city-only on-site assumption.
            if item.source_provider != "manual" and src_key == (
                target.source_provider,
                target.source_key,
                target.external_id,
            ):
                target.work_mode = item.work_mode
                target.deadline = item.deadline or target.deadline
                target.academic_requirements = (
                    item.academic_requirements or target.academic_requirements
                )
                if item.host_type != "unknown":
                    target.host_type = item.host_type
                if item.title == target.title:
                    if item.role_category:
                        target.role_category = item.role_category
                    if item.description:
                        target.description = item.description
                        target.required_skills = item.required_skills
                        target.internship_duration = item.internship_duration
                        target.stipend_min = item.stipend_min
                        target.stipend_max = item.stipend_max
                        target.currency = item.currency
                        target.stipend_period = item.stipend_period
                    if item.apply_url:
                        target.apply_url = item.apply_url
                        by_url[canon_url] = match_idx
            if not target.description and item.description:
                target.description = item.description
            if target.stipend_min is None and item.stipend_min is not None:
                target.stipend_min = item.stipend_min
                target.stipend_max = item.stipend_max
                target.currency = item.currency
                target.stipend_period = item.stipend_period
            if target.academic_requirements is None and item.academic_requirements:
                target.academic_requirements = item.academic_requirements
            if target.host_type == "unknown" and item.host_type != "unknown":
                target.host_type = item.host_type
            if target.deadline is None and item.deadline:
                target.deadline = item.deadline
            existing_prov = {
                (p.get("provider"), p.get("source_key"), p.get("external_id"))
                for p in target.provenance
            }
            for prov in item.provenance:
                pkey = (prov.get("provider"), prov.get("source_key"), prov.get("external_id"))
                if pkey not in existing_prov:
                    target.provenance.append(prov)
                    existing_prov.add(pkey)
            updated += 1
            deduplicated += 1
        else:
            new_idx = len(merged)
            merged.append(item)
            by_source_ext[src_key] = new_idx
            if canon_url:
                by_url[canon_url] = new_idx
            if fp:
                by_fingerprint[fp] = new_idx
            created += 1

    return merged, created, updated, deduplicated
