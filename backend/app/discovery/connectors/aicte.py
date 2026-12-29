"""Opt-in experimental adapter for the anonymous AICTE catalogue.

The observed frontend contract is not an officially supported API. Enable only
after obtaining permission. No login, cookies, challenge handling or retries.
"""

from __future__ import annotations

import asyncio
import json
import re
from datetime import UTC, date, datetime, time, timedelta, timezone
from urllib.robotparser import RobotFileParser

import httpx

from app.discovery.academic import AcademicRequirements
from app.discovery.base import BaseConnector, ConnectorError
from app.discovery.schemas import RawPosting

ORIGIN = "https://internship.aicte-india.org"
CATALOGUE = ORIGIN + "/api/v1/catalogue/internships"
PAGE_SIZE = 12
MAX_PAGES = 3
MAX_BYTES = 1_000_000
IST = timezone(timedelta(hours=5, minutes=30))
_ID = re.compile(r"1-INTERNSHIP(?:GOV)?_[a-zA-Z0-9]{8,100}")
_DEGREE = re.compile(r"(?:btech|be|bsc|bca|bcom|mtech|me|msc|mca|mba|phd)")
_HOST = {
    "government": "government",
    "corporate": "private",
    "msme": "private",
    "ngo": "nonprofit",
}


def _text(value, limit=5000):
    return value.strip()[:limit] if isinstance(value, str) else ""


def _labels(value):
    return [_text(v, 200) for v in value[:100] if _text(v, 200)] if isinstance(value, list) else []


def _date(value, *, deadline=False):
    try:
        return datetime.combine(
            date.fromisoformat(value), time.max if deadline else time.min, IST
        ).astimezone(UTC)
    except (TypeError, ValueError):
        return None


def parse_posting(item):
    if not isinstance(item, dict) or item.get("isOpen") is not True:
        return None
    ident = _text(item.get("id"), 150)
    title = _text(item.get("title"), 300)
    company = _text(item.get("organization"), 250)
    if not _ID.fullmatch(ident) or not title or not company:
        return None
    # Flattened eligibility labels may mix degrees, branches and equivalents.
    # Only interpret an unambiguous degree-only list as a degree constraint.
    labels = _labels(item.get("eligibility"))
    degrees = (
        labels
        if labels
        and len(labels) <= 50
        and all(_DEGREE.fullmatch(re.sub(r"[^a-z]", "", label.lower())) for label in labels)
        else []
    )
    requirements = (
        AcademicRequirements(degrees=degrees, evidence="; ".join(labels)[:5000]) if labels else None
    )
    display = _text(item.get("stipendDisplay"), 100)
    minimum, maximum = item.get("stipend"), item.get("stipendMax")
    stipend = {}
    if display.casefold() == "unpaid":
        stipend = {"stipend_min": 0, "stipend_max": 0, "currency": "INR"}
    elif "₹" in display and type(minimum) is int and minimum >= 0:
        stipend = {
            "stipend_min": minimum,
            "stipend_max": maximum if type(maximum) is int and maximum >= minimum else minimum,
            "currency": "INR",
            "stipend_period": "month" if "/ month" in display.casefold() else None,
        }
    location = ", ".join(
        dict.fromkeys(
            filter(None, [_text(item.get("location"), 250), _text(item.get("state"), 100)])
        )
    )
    # Keep the actual published location. In particular, remote alone is not India.
    duration = _text(item.get("duration"), 100)
    skills = _labels(item.get("skills"))
    description = "\n".join(
        filter(
            None,
            [
                _text(item.get("description"), 20000),
                _text(item.get("responsibilities"), 5000),
                f"Duration: {duration}" if duration else "",
                f"Skills: {', '.join(skills)}" if skills else "",
                f"Academic eligibility: {'; '.join(labels)}" if labels else "",
            ],
        )
    )
    url = ORIGIN + "/internships/" + ident
    return RawPosting(
        external_id=ident,
        title=title,
        company=company,
        location=location or None,
        work_mode_hint=_text(item.get("mode"), 20) or None,
        employment_type="internship",
        description=description or None,
        source_url=url,
        apply_url=url,
        source_name="AICTE Internship Portal",
        source_provider="aicte",
        source_key="aicte-internship",
        posted_at=_date(item.get("postedDate")),
        deadline=_date(item.get("deadline"), deadline=True),
        academic_requirements=requirements,
        host_type=_HOST.get(_text(item.get("category"), 80).casefold(), "unknown"),
        raw_metadata=stipend,
    )


class AICTEConnector(BaseConnector):
    provider = "aicte"

    def __init__(self, *args, max_pages=MAX_PAGES, **kwargs):
        super().__init__(*args, **kwargs)
        self.next_page = 2
        self.max_pages = min(MAX_PAGES, max(1, max_pages))
        self.coverage_note = None

    async def _read(self, client, url, *, params=None, content_type):
        # Never carry a session between requests, including server-set cookies.
        client.cookies.clear()
        try:
            async with client.stream("GET", url, params=params) as response:
                if response.status_code != 200:
                    kind = "rate_limited" if response.status_code == 429 else "http_error"
                    raise ConnectorError(kind, f"AICTE HTTP {response.status_code}; stopped")
                if content_type not in response.headers.get("content-type", "").lower():
                    raise ConnectorError("invalid_payload", "AICTE unexpected content type")
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > MAX_BYTES:
                        raise ConnectorError("invalid_payload", "AICTE response exceeds byte limit")
                return bytes(body)
        except httpx.HTTPError as exc:
            raise ConnectorError("http_error", "AICTE request failed; stopped") from exc

    async def fetch_postings(self, external_key, display_name):
        self.coverage_note = None
        if external_key != "aicte-internship":
            raise ConnectorError("invalid_source", "Unknown AICTE catalogue")
        async with httpx.AsyncClient(
            transport=self._transport,
            timeout=min(self.config.timeout_seconds, 7),
            follow_redirects=False,
            headers={
                "User-Agent": self.config.user_agent,
                "Accept": "application/json, text/plain",
            },
        ) as client:
            robots = await self._read(client, ORIGIN + "/robots.txt", content_type="text/plain")
            policy = RobotFileParser()
            policy.parse(robots.decode("utf-8", errors="replace").splitlines())
            if (
                not policy.can_fetch("TiroKors", CATALOGUE)
                or (policy.crawl_delay("TiroKors") or 0) > 2
                or policy.request_rate("TiroKors")
            ):
                raise ConnectorError("policy_blocked", "AICTE robots policy requires review")
            posts = {}
            malformed = 0
            page = 1
            for scanned in range(1, self.max_pages + 1):
                await asyncio.sleep(2)
                payload = await self._read(
                    client,
                    CATALOGUE,
                    params={"sort": "newest", "page": page, "pageSize": PAGE_SIZE},
                    content_type="application/json",
                )
                try:
                    data = json.loads(payload)
                    items, total_pages = data["items"], data["totalPages"]
                    if (
                        type(total_pages) is not int
                        or total_pages < 0
                        or data["page"] != page
                        or data["pageSize"] != PAGE_SIZE
                        or not isinstance(items, list)
                        or len(items) > PAGE_SIZE
                        or (not items and page < total_pages)
                    ):
                        raise ValueError
                except (ValueError, TypeError, KeyError) as exc:
                    raise ConnectorError(
                        "invalid_payload", "AICTE catalogue schema changed"
                    ) from exc
                for item in items:
                    posting = parse_posting(item)
                    if posting:
                        posts[posting.external_id] = posting
                    elif not isinstance(item, dict) or item.get("isOpen") is not False:
                        malformed += 1
                if page >= total_pages or scanned == self.max_pages:
                    break
                page = (
                    self.next_page if page == 1 and 2 <= self.next_page <= total_pages else page + 1
                )
            if malformed or scanned < total_pages:
                self.coverage_note = (
                    f"Bounded AICTE scan: {scanned}/{total_pages} pages; "
                    f"{malformed} unsupported rows. Partial coverage."
                )
            if malformed and not posts:
                raise ConnectorError("invalid_payload", "No recognizable AICTE rows")
            self.next_page = page + 1 if page < total_pages else 2
            return list(posts.values())
