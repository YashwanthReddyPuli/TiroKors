"""Bounded, read-only recall audit over enabled verified public ATS boards (TK-15).

Checks India internship candidates rejected for role, location, or internship type,
and same-title matches with different posting IDs. Never stores raw descriptions or PII.
"""

from __future__ import annotations

import asyncio
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[2] / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.discovery.deduplication import deduplicate_opportunities
from app.discovery.quality.internship import evaluate_internship_eligibility
from app.discovery.service import DiscoveryService, normalize_posting, screen


async def run_recall_audit() -> dict[str, object]:
    svc = DiscoveryService(use_db=False)
    targets = [
        s
        for s in svc.catalog
        if s.provider in svc._connectors and s.enabled and s.policy_status == "verified"
    ]
    sem = asyncio.Semaphore(8)
    reasons: Counter[str] = Counter()
    rejected_india_candidates: list[dict[str, str]] = []
    ambig_location_interns: list[dict[str, str]] = []
    kept_items = []
    same_title_groups: dict[tuple[str, str], list[dict[str, str | None]]] = defaultdict(list)

    async def _fetch_one(cap):
        async with sem:
            try:
                res = await svc._connectors[cap.provider].fetch_postings(
                    cap.external_key, cap.display_name
                )
                rows = res[0] if isinstance(res, tuple) else res
                return cap, rows, None
            except Exception as exc:  # noqa: BLE001
                return cap, [], type(exc).__name__

    results = await asyncio.gather(*(_fetch_one(c) for c in targets))
    for cap, rows, err in results:
        if err:
            reasons[f"connector_err:{err}"] += 1
            continue
        for raw in rows:
            item = normalize_posting(raw)
            screen.locate(item)
            intern_res = evaluate_internship_eligibility(
                raw.title,
                employment_type=raw.employment_type,
                description=raw.description,
                deadline=raw.deadline,
            )
            role_cat = screen.role(item, None, [])

            if item.eligibility_status == "eligible":
                if not intern_res.is_internship:
                    if any(
                        k in (raw.title + " " + (raw.employment_type or "")).lower()
                        for k in ("intern", "trainee", "student", "apprentice", "2026", "2027")
                    ):
                        reasons["rejected_internship_type_with_india_loc"] += 1
                        rejected_india_candidates.append(
                            {
                                "stage": "internship_type",
                                "provider": cap.provider,
                                "board_id": cap.external_key,
                                "posting_id": raw.external_id,
                                "title": raw.title,
                                "location": raw.location or "",
                                "reason": intern_res.reason,
                            }
                        )
                elif role_cat is None:
                    reasons["rejected_role_with_india_intern"] += 1
                    rejected_india_candidates.append(
                        {
                            "stage": "role",
                            "provider": cap.provider,
                            "board_id": cap.external_key,
                            "posting_id": raw.external_id,
                            "title": raw.title,
                            "location": raw.location or "",
                            "reason": "no_role_match",
                        }
                    )
                else:
                    reasons["kept_eligible"] += 1
                    kept_items.append(item)
                    same_title_groups[(cap.external_key, raw.title)].append(
                        {"posting_id": raw.external_id, "location": raw.location}
                    )
            elif item.eligibility_status == "needs_review" and intern_res.is_internship:
                reasons["rejected_location_needs_review_intern"] += 1
                ambig_location_interns.append(
                    {
                        "provider": cap.provider,
                        "board_id": cap.external_key,
                        "posting_id": raw.external_id,
                        "title": raw.title,
                        "location": raw.location or "",
                        "reason": item.eligibility_reason or "",
                    }
                )
            else:
                reasons[f"other:{item.eligibility_status}"] += 1

    deduped, _, _, dup_collapsed = deduplicate_opportunities([], kept_items)
    multi_id = {
        f"{k[0]}::{k[1]}": v for k, v in same_title_groups.items() if len(v) > 1
    }
    return {
        "targets_checked": len(targets),
        "counts_by_reason": dict(reasons),
        "kept_pre_dedupe": len(kept_items),
        "kept_post_dedupe": len(deduped),
        "duplicates_collapsed": dup_collapsed,
        "same_title_multi_id": multi_id,
        "rejected_india_candidates_sample": rejected_india_candidates[:25],
        "ambig_location_interns_sample": ambig_location_interns[:15],
    }


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run_recall_audit()), indent=2))
