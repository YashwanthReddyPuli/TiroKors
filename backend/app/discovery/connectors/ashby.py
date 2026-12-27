"""Ashby public Posting API connector."""

from __future__ import annotations

from datetime import datetime

from app.discovery.base import BaseConnector, ConnectorError
from app.discovery.schemas import RawPosting


def _parse_iso_datetime(value: object) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


class AshbyConnector(BaseConnector):
    """Fetches public postings from api.ashbyhq.com."""

    provider = "ashby"

    async def fetch_postings(self, external_key: str, display_name: str) -> list[RawPosting]:
        url = f"https://api.ashbyhq.com/posting-api/job-board/{external_key}"
        payload = await self._get_json(url)
        if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
            raise ConnectorError("invalid_payload", "Ashby response missing 'jobs' list")

        postings: list[RawPosting] = []
        for item in payload["jobs"]:
            if not isinstance(item, dict):
                continue
            job_id = item.get("id")
            title = item.get("title")
            if not isinstance(job_id, str) or not isinstance(title, str) or not title.strip():
                continue

            location = item.get("location") if isinstance(item.get("location"), str) else None
            workplace = item.get("workplaceType")
            work_mode_hint = workplace if isinstance(workplace, str) else None
            employment_type = (
                item.get("employmentType") if isinstance(item.get("employmentType"), str) else None
            )
            is_remote = item.get("isRemote") if isinstance(item.get("isRemote"), bool) else None

            desc_plain = item.get("descriptionPlain")
            desc_html = item.get("descriptionHtml")
            description = (
                desc_plain
                if isinstance(desc_plain, str) and desc_plain.strip()
                else (desc_html if isinstance(desc_html, str) else None)
            )
            apply_url = item.get("applyUrl") if isinstance(item.get("applyUrl"), str) else None
            job_url = item.get("jobUrl") if isinstance(item.get("jobUrl"), str) else None

            postings.append(
                RawPosting(
                    external_id=job_id,
                    title=title.strip(),
                    company=display_name,
                    location=location,
                    work_mode_hint=work_mode_hint,
                    employment_type=employment_type,
                    description=description,
                    apply_url=apply_url or job_url,
                    source_url=job_url or apply_url,
                    source_name=f"Ashby ({display_name})",
                    source_provider=self.provider,
                    source_key=external_key,
                    posted_at=_parse_iso_datetime(item.get("publishedAt")),
                    is_remote_hint=is_remote,
                )
            )
        return postings
