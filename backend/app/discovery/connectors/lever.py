"""Lever public Postings API connector."""

from __future__ import annotations

from datetime import UTC, datetime

from app.discovery.base import BaseConnector, ConnectorError
from app.discovery.schemas import RawPosting


def _parse_epoch_ms(value: object) -> datetime | None:
    if isinstance(value, (int, float)) and value > 0:
        return datetime.fromtimestamp(value / 1000.0, tz=UTC)
    return None


class LeverConnector(BaseConnector):
    """Fetches public postings from api.lever.co."""

    provider = "lever"

    async def fetch_postings(self, external_key: str, display_name: str) -> list[RawPosting]:
        url = f"https://api.lever.co/v0/postings/{external_key}?mode=json"
        payload = await self._get_json(url)
        if not isinstance(payload, list):
            raise ConnectorError("invalid_payload", "Lever response must be a JSON list")

        postings: list[RawPosting] = []
        for item in payload:
            if not isinstance(item, dict):
                continue
            job_id = item.get("id")
            title = item.get("text")
            if not isinstance(job_id, str) or not isinstance(title, str) or not title.strip():
                continue

            categories = item.get("categories")
            cat_dict = categories if isinstance(categories, dict) else {}
            location = cat_dict.get("location") if isinstance(cat_dict.get("location"), str) else None
            commitment = (
                cat_dict.get("commitment") if isinstance(cat_dict.get("commitment"), str) else None
            )
            workplace = item.get("workplaceType")
            work_mode_hint = workplace if isinstance(workplace, str) else None

            desc_plain = item.get("descriptionPlain")
            desc_html = item.get("description")
            description = (
                desc_plain
                if isinstance(desc_plain, str) and desc_plain.strip()
                else (desc_html if isinstance(desc_html, str) else None)
            )
            apply_url = item.get("applyUrl") if isinstance(item.get("applyUrl"), str) else None
            hosted_url = item.get("hostedUrl") if isinstance(item.get("hostedUrl"), str) else None

            postings.append(
                RawPosting(
                    external_id=job_id,
                    title=title.strip(),
                    company=display_name,
                    location=location,
                    work_mode_hint=work_mode_hint,
                    employment_type=commitment,
                    description=description,
                    apply_url=apply_url or hosted_url,
                    source_url=hosted_url or apply_url,
                    source_name=f"Lever ({display_name})",
                    source_provider=self.provider,
                    source_key=external_key,
                    posted_at=_parse_epoch_ms(item.get("createdAt")),
                )
            )
        return postings
