"""Greenhouse public Job Board API connector."""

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


class GreenhouseConnector(BaseConnector):
    """Fetches public postings from boards-api.greenhouse.io."""

    provider = "greenhouse"

    async def fetch_postings(self, external_key: str, display_name: str) -> list[RawPosting]:
        url = f"https://boards-api.greenhouse.io/v1/boards/{external_key}/jobs?content=true"
        payload = await self._get_json(url)
        if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
            raise ConnectorError("invalid_payload", "Greenhouse response missing 'jobs' list")

        postings: list[RawPosting] = []
        for item in payload["jobs"]:
            if not isinstance(item, dict):
                continue
            job_id = item.get("id")
            title = item.get("title")
            if job_id is None or not isinstance(title, str) or not title.strip():
                continue

            location_obj = item.get("location")
            location_name = (
                location_obj.get("name")
                if isinstance(location_obj, dict) and isinstance(location_obj.get("name"), str)
                else None
            )
            absolute_url = item.get("absolute_url")
            apply_url = absolute_url if isinstance(absolute_url, str) else None
            content = item.get("content")
            description = content if isinstance(content, str) else None

            postings.append(
                RawPosting(
                    external_id=str(job_id),
                    title=title.strip(),
                    company=display_name,
                    location=location_name,
                    description=description,
                    apply_url=apply_url,
                    source_url=apply_url,
                    source_name=f"Greenhouse ({display_name})",
                    source_provider=self.provider,
                    source_key=external_key,
                    posted_at=_parse_iso_datetime(item.get("updated_at")),
                    raw_metadata={"departments": item.get("departments", [])},
                )
            )
        return postings
