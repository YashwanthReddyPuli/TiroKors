"""SmartRecruiters public Posting API adapter with bounded offset pagination."""

from __future__ import annotations

import re
from datetime import datetime

from app.discovery.base import ConnectorError
from app.discovery.india_expansion.base import BaseExpansionAdapter
from app.discovery.schemas import RawPosting


def _parse_iso(value: object) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _format_location(loc: object) -> str | None:
    if not isinstance(loc, dict):
        return None
    city = loc.get("city")
    country = loc.get("country")
    if isinstance(country, str) and len(country) == 2:
        country = "India" if country.lower() == "in" else country.upper()
    remote = loc.get("remote")
    parts = [str(p).strip() for p in (city, country) if isinstance(p, str) and p.strip()]
    base = ", ".join(parts) if parts else None
    if remote is True:
        return f"Remote - {base}" if base else "Remote"
    return base


class SmartRecruitersAdapter(BaseExpansionAdapter):
    """Fetches public postings from api.smartrecruiters.com/v1/companies/{id}/postings."""

    source_type = "smartrecruiters"

    async def description(self, board: str, uid: str) -> str | None:
        # Never follow a posting's ref or application URL.
        if not all(re.fullmatch(r"[A-Za-z0-9_-]{1,128}", part) for part in (board, uid)):
            raise ConnectorError("invalid_payload", "Invalid board or listing identifier")
        detail = await self._get_json(
            f"https://api.smartrecruiters.com/v1/companies/{board}/postings/{uid}"
        )
        ad = detail.get("jobAd") if isinstance(detail, dict) else None
        sections = ad.get("sections") if isinstance(ad, dict) else None
        if not isinstance(sections, dict):
            return None
        parts = []
        for key in ("jobDescription", "qualifications", "additionalInformation"):
            section = sections.get(key)
            if isinstance(section, dict) and isinstance(section.get("text"), str):
                parts.append(section["text"][:30000])
        return "\n".join(parts) or None

    async def fetch_postings(
        self, board_id: str, company_name: str
    ) -> tuple[list[RawPosting], int]:
        postings: list[RawPosting] = []
        pages = 0
        offset = 0
        limit = min(max(self.config.page_size, 1), 100)

        for _ in range(self.config.max_pages):
            url = (
                f"https://api.smartrecruiters.com/v1/companies/{board_id}/postings"
                f"?country=in&limit={limit}&offset={offset}"
            )
            payload = await self._get_json(url)
            if not isinstance(payload, dict) or not isinstance(payload.get("content"), list):
                raise ConnectorError(
                    "invalid_payload", "SmartRecruiters response missing 'content' list"
                )
            pages += 1
            batch = payload["content"]
            if not batch:
                break

            for item in batch:
                if not isinstance(item, dict):
                    continue
                job_id = item.get("id")
                title = item.get("name")
                if not job_id or not isinstance(title, str) or not title.strip():
                    continue

                loc_obj = item.get("location")
                location_str = _format_location(loc_obj)
                is_remote = (
                    loc_obj.get("remote")
                    if isinstance(loc_obj, dict) and isinstance(loc_obj.get("remote"), bool)
                    else None
                )
                type_obj = item.get("typeOfEmployment")
                emp_type = (
                    type_obj.get("label")
                    if isinstance(type_obj, dict) and isinstance(type_obj.get("label"), str)
                    else None
                )
                ref = item.get("ref")
                apply_url = (
                    f"https://jobs.smartrecruiters.com/{board_id}/{job_id}"
                    if job_id
                    else (ref if isinstance(ref, str) else None)
                )

                postings.append(
                    RawPosting(
                        external_id=str(job_id),
                        title=title.strip(),
                        company=company_name,
                        location=location_str,
                        employment_type=emp_type,
                        apply_url=apply_url,
                        source_url=apply_url,
                        source_name=f"SmartRecruiters ({company_name})",
                        source_provider=self.source_type,
                        source_key=board_id,
                        posted_at=_parse_iso(item.get("releasedDate")),
                        is_remote_hint=is_remote,
                    )
                )

            total_found = payload.get("totalFound")
            offset += len(batch)
            if len(batch) < limit or (isinstance(total_found, int) and offset >= total_found):
                break

        return postings, pages
