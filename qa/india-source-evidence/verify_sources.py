"""Read-only verification script for additional India CS/product/quant ATS sources (TK-14).

Excludes every existing board and duplicate employer in registry/manifest.
Outputs JSON evidence without job descriptions, secrets, or personal data.
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.discovery.eligibility import evaluate_india_eligibility
from app.discovery.india_expansion import INDIA_EXPANSION_MANIFEST
from app.discovery.normalizer import normalize_posting
from app.discovery.quality.internship import evaluate_internship_eligibility
from app.discovery.registry import get_full_source_catalog
from app.discovery.schemas import RawPosting

# Additional India-hiring CS, product, and quant employers (excluding existing registry/manifest).
CANDIDATE_BOARDS: list[tuple[str, str, str]] = [
    ("greenhouse", "imc", "IMC Trading"),
    ("greenhouse", "point72", "Point72"),
    ("greenhouse", "jumptrading", "Jump Trading"),
    ("greenhouse", "worldquant", "WorldQuant"),
    ("greenhouse", "akunacapital", "Akuna Capital"),
    ("greenhouse", "optiverus", "Optiver US"),
    ("greenhouse", "zenoti", "Zenoti"),
    ("greenhouse", "commvault", "Commvault"),
    ("greenhouse", "druva", "Druva"),
    ("greenhouse", "qualtrics", "Qualtrics"),
    ("greenhouse", "dropbox", "Dropbox"),
    ("greenhouse", "block", "Block"),
    ("greenhouse", "braze", "Braze"),
    ("greenhouse", "toast", "Toast"),
    ("greenhouse", "mixpanel", "Mixpanel"),
    ("greenhouse", "samsara", "Samsara"),
    ("greenhouse", "flexport", "Flexport"),
    ("ashby", "prosus", "Prosus"),
    ("ashby", "clickhouse", "ClickHouse"),
    ("ashby", "temporal", "Temporal"),
    ("ashby", "notion", "Notion"),
]


def _feed_url(provider: str, board_id: str) -> str:
    if provider == "greenhouse":
        return f"https://boards-api.greenhouse.io/v1/boards/{board_id}/jobs?content=false"
    if provider == "lever":
        return f"https://api.lever.co/v0/postings/{board_id}?mode=json"
    if provider == "ashby":
        return f"https://api.ashbyhq.com/posting-api/job-board/{board_id}"
    raise ValueError(f"Unsupported provider: {provider}")


def _extract_raw_postings(
    provider: str, board_id: str, employer: str, payload: object
) -> list[RawPosting]:
    rows = payload if isinstance(payload, list) else (
        payload.get("jobs", []) if isinstance(payload, dict) else []
    )
    out: list[RawPosting] = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or item.get("text") or "").strip()
        if not title:
            continue
        ext_id = str(item.get("id") or "")
        loc = item.get("location")
        if isinstance(loc, dict):
            loc_str = str(loc.get("name") or "")
        elif provider == "lever" and isinstance(item.get("categories"), dict):
            loc_str = str(item["categories"].get("location") or "")
        else:
            loc_str = str(loc or "")
        emp_type = str(
            item.get("employmentType")
            or (item.get("categories") or {}).get("commitment")
            or ""
        ) or None
        out.append(
            RawPosting(
                external_id=ext_id,
                title=title,
                company=employer,
                location=loc_str or None,
                employment_type=emp_type,
                source_name=f"{provider.title()} ({employer})",
                source_provider=provider,
                source_key=board_id,
            )
        )
    return out


async def verify_all() -> dict[str, object]:
    existing_keys = {
        (s.provider.lower(), s.external_key.lower()) for s in get_full_source_catalog()
    } | {
        (m.source_type.lower(), m.verified_board_id.lower()) for m in INDIA_EXPANSION_MANIFEST
    }
    existing_employers = {
        s.display_name.lower() for s in get_full_source_catalog()
    } | {
        m.company_name.lower() for m in INDIA_EXPANSION_MANIFEST
    }

    sources_out: list[dict[str, object]] = []
    failures: list[dict[str, str]] = []

    async with httpx.AsyncClient(
        timeout=12.0,
        headers={"User-Agent": "TiroKors-TK14-Verifier/0.1.0", "Accept": "application/json"},
    ) as client:
        for provider, board_id, employer in CANDIDATE_BOARDS:
            if (provider, board_id.lower()) in existing_keys or employer.lower() in existing_employers:
                failures.append(
                    {
                        "provider": provider,
                        "board_id": board_id,
                        "employer": employer,
                        "error": "excluded_duplicate_existing_board_or_employer",
                    }
                )
                continue

            await asyncio.sleep(0.25)
            feed_url = _feed_url(provider, board_id)
            checked_utc = datetime.now(UTC).isoformat()
            try:
                resp = await client.get(feed_url)
                if resp.status_code != 200:
                    failures.append(
                        {
                            "provider": provider,
                            "board_id": board_id,
                            "employer": employer,
                            "error": f"http_{resp.status_code}",
                        }
                    )
                    continue
                raw_list = _extract_raw_postings(provider, board_id, employer, resp.json())
            except (httpx.HTTPError, ValueError) as exc:
                failures.append(
                    {
                        "provider": provider,
                        "board_id": board_id,
                        "employer": employer,
                        "error": type(exc).__name__,
                    }
                )
                continue

            india_count = 0
            eligible_internships: list[dict[str, str]] = []
            for raw in raw_list:
                norm = normalize_posting(raw)
                elig_status, _, _ = evaluate_india_eligibility(norm)
                if elig_status != "eligible":
                    continue
                india_count += 1
                if evaluate_internship_eligibility(
                    raw.title, employment_type=raw.employment_type
                ).is_internship:
                    eligible_internships.append(
                        {
                            "posting_id": raw.external_id,
                            "title": raw.title,
                            "location": raw.location or "",
                        }
                    )

            sources_out.append(
                {
                    "provider": provider,
                    "board_id": board_id,
                    "employer": employer,
                    "public_feed_url": feed_url,
                    "checked_utc": checked_utc,
                    "total_postings": len(raw_list),
                    "india_count": india_count,
                    "eligible_internship_count": len(eligible_internships),
                    "eligible_internships": eligible_internships,
                }
            )

    return {
        "ticket": "TK-14",
        "checked_utc": datetime.now(UTC).isoformat(),
        "excluded_existing_boards_count": len(existing_keys),
        "boards_verified_count": len(sources_out),
        "total_india_postings_observed": sum(int(s["india_count"]) for s in sources_out),
        "total_eligible_internships_observed": sum(
            int(s["eligible_internship_count"]) for s in sources_out
        ),
        "sources": sources_out,
        "failures": failures,
    }


def main() -> None:
    report = asyncio.run(verify_all())
    out_path = Path(__file__).resolve().parent / "evidence.json"
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        f"Verified {report['boards_verified_count']} boards | "
        f"India postings: {report['total_india_postings_observed']} | "
        f"Eligible internships: {report['total_eligible_internships_observed']} | "
        f"Failures: {len(report['failures'])}"
    )


if __name__ == "__main__":
    main()
