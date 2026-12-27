"""Conservative cross-source deduplication preserving provenance and distinct openings."""

from __future__ import annotations

import re

from app.discovery.deduplication import canonicalize_url
from app.discovery.schemas import NormalizedOpportunity

_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def _norm(value: str | None) -> str:
    return _NON_ALNUM.sub(" ", (value or "").lower()).strip()


def conservative_dedupe_key(opp: NormalizedOpportunity) -> str | None:
    """Only match when company, title, and explicit location/work_mode all align."""
    company = _norm(opp.company)
    title = _norm(opp.title)
    loc = _norm(opp.location)
    if not company or not title or not loc:
        return None
    return f"{company}::{title}::{loc}"


def deduplicate_conservative(
    existing: list[NormalizedOpportunity],
    incoming: list[NormalizedOpportunity],
) -> tuple[list[NormalizedOpportunity], int, int]:
    """Deduplicate by (provider, key, ext_id), canonical URL, or conservative fingerprint."""
    merged = [item.model_copy(deep=True) for item in existing]
    by_ext: dict[tuple[str, str, str], int] = {}
    by_url: dict[str, int] = {}
    by_fp: dict[str, int] = {}

    for i, item in enumerate(merged):
        by_ext[(item.source_provider, item.source_key, item.external_id)] = i
        cu = canonicalize_url(item.apply_url)
        if cu:
            by_url[cu] = i
        fp = conservative_dedupe_key(item)
        if fp:
            by_fp[fp] = i

    created = 0
    deduped = 0
    for item in incoming:
        ext_key = (item.source_provider, item.source_key, item.external_id)
        cu = canonicalize_url(item.apply_url)
        fp = conservative_dedupe_key(item)

        idx = by_ext.get(ext_key)
        if idx is None and cu:
            idx = by_url.get(cu)
        if idx is None and fp:
            idx = by_fp.get(fp)

        if idx is not None:
            target = merged[idx]
            seen_prov = {
                (p.get("provider"), p.get("source_key"), p.get("external_id"))
                for p in target.provenance
            }
            for prov in item.provenance:
                pk = (prov.get("provider"), prov.get("source_key"), prov.get("external_id"))
                if pk not in seen_prov:
                    target.provenance.append(prov)
                    seen_prov.add(pk)
            deduped += 1
        else:
            new_idx = len(merged)
            merged.append(item.model_copy(deep=True))
            by_ext[ext_key] = new_idx
            if cu:
                by_url[cu] = new_idx
            if fp:
                by_fp[fp] = new_idx
            created += 1

    return merged, created, deduped
