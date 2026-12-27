"""Repeatable discovery accuracy and India eligibility diagnostic harness.

Imports production discovery modules read-only without modifying production code.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections import Counter
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[2] / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.discovery.deduplication import deduplicate_opportunities
from app.discovery.eligibility import evaluate_india_eligibility
from app.discovery.filters import classify_role_category, is_internship_posting
from app.discovery.normalizer import normalize_posting
from app.discovery.schemas import NormalizedOpportunity, RawPosting
from app.discovery.service import DiscoveryService


def audit_postings(
    postings_by_source: dict[str, list[RawPosting]],
    excluded_keywords: list[str] | None = None,
) -> dict[str, object]:
    """Run all 10 diagnostic stages over raw postings without mutating production DB."""
    per_source: dict[str, dict[str, int]] = {}
    rejection_reasons: Counter[str] = Counter()
    eligibility_counts: Counter[str] = Counter()
    work_mode_counts: Counter[str] = Counter()
    country_counts: Counter[str] = Counter()
    role_counts: Counter[str] = Counter()

    total_fetched = 0
    total_normalized = 0
    total_internships = 0
    total_role_kept = 0
    total_expired = 0
    eligible_candidates: list[NormalizedOpportunity] = []

    for source_key, raw_list in postings_by_source.items():
        s_fetched = len(raw_list)
        s_norm = 0
        s_intern = 0
        s_role = 0
        s_elig = 0
        total_fetched += s_fetched

        for raw in raw_list:
            norm = normalize_posting(raw)
            s_norm += 1
            total_normalized += 1
            work_mode_counts[norm.work_mode] += 1

            if norm.listing_status == "expired":
                total_expired += 1
                rejection_reasons["expired_deadline"] += 1
                continue

            if not is_internship_posting(raw.title, raw.employment_type, raw.description):
                rejection_reasons["not_internship"] += 1
                continue
            s_intern += 1
            total_internships += 1

            category = classify_role_category(norm, excluded_keywords=excluded_keywords)
            if category is None:
                rejection_reasons["role_or_excluded_filtered"] += 1
                continue
            norm.role_category = category
            role_counts[category] += 1
            s_role += 1
            total_role_kept += 1

            elig_status, elig_reason, country_code = evaluate_india_eligibility(norm)
            norm.eligibility_status = elig_status
            norm.eligibility_reason = elig_reason
            norm.country_code = country_code
            eligibility_counts[elig_status] += 1
            country_counts[country_code or "unknown"] += 1

            if elig_status != "eligible":
                rejection_reasons[f"eligibility_{elig_status}"] += 1
                continue

            s_elig += 1
            eligible_candidates.append(norm)

        per_source[source_key] = {
            "fetched": s_fetched,
            "normalized": s_norm,
            "internships": s_intern,
            "role_kept": s_role,
            "india_eligible": s_elig,
        }

    deduped, _created_count, _, duplicates_removed = deduplicate_opportunities([], eligible_candidates)

    return {
        "total_fetched": total_fetched,
        "total_normalized": total_normalized,
        "total_expired_removed": total_expired,
        "total_internships": total_internships,
        "total_role_kept": total_role_kept,
        "duplicates_removed": duplicates_removed,
        "final_eligible_count": len(deduped),
        "per_source": per_source,
        "eligibility_counts": dict(eligibility_counts),
        "work_mode_counts": dict(work_mode_counts),
        "country_counts": dict(country_counts),
        "role_counts": dict(role_counts),
        "rejection_reasons": dict(rejection_reasons),
    }


async def run_live_diagnostic() -> dict[str, object]:
    """Fetch bounded live postings from enabled verified boards only and audit them."""
    svc = DiscoveryService(use_db=False)
    targets = [
        s
        for s in svc.catalog
        if s.provider in svc._connectors and s.enabled and s.policy_status == "verified"
    ]
    postings_by_source: dict[str, list[RawPosting]] = {}
    for cap in targets:
        key = f"{cap.provider}/{cap.external_key}"
        postings_by_source[key] = await svc._connectors[cap.provider].fetch_postings(
            cap.external_key, cap.display_name
        )
    return audit_postings(postings_by_source)


def main() -> None:
    parser = argparse.ArgumentParser(description="TiroKors Discovery Accuracy Diagnostic")
    parser.add_argument("--live", action="store_true", help="Run against enabled verified ATS boards")
    args = parser.parse_args()

    if args.live:
        report = asyncio.run(run_live_diagnostic())
    else:
        from fixtures import build_synthetic_regression_suite

        report = audit_postings({"synthetic/regression": [c.posting for c in build_synthetic_regression_suite()]})
    print(json.dumps(report, indent=2, default=str))


if __name__ == "__main__":
    main()
