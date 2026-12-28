"""Standardized adapter base with timeouts, bounded pagination, retries, and host allowlist."""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from app.discovery.base import ConnectorError, redact_sensitive
from app.discovery.pacing import ProviderGate, retry_delay
from app.discovery.schemas import RawPosting

EXPANSION_ALLOWED_HOSTS: frozenset[str] = frozenset(
    {
        "boards-api.greenhouse.io",
        "api.lever.co",
        "api.ashbyhq.com",
        "api.smartrecruiters.com",
    }
)


def validate_expansion_host(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ConnectorError("invalid_url", f"Disallowed scheme or missing host: {url}")
    if parsed.hostname.lower() not in EXPANSION_ALLOWED_HOSTS:
        raise ConnectorError(
            "disallowed_host", f"Host '{parsed.hostname}' is outside expansion allowlist"
        )
    return url


@dataclass(frozen=True)
class ExpansionHttpConfig:
    timeout_seconds: float = 12.0
    max_retries: int = 2
    backoff_base_seconds: float = 0.5
    max_pages: int = 5
    page_size: int = 100
    max_concurrency: int = 5
    user_agent: str = "TiroKors/1.0.0-rc.1 (+https://github.com/YashwanthReddyPuli/TiroKors)"


class BaseExpansionAdapter(ABC):
    """Abstract base for paginated, rate-limited public ATS adapters."""

    source_type: str

    def __init__(
        self,
        config: ExpansionHttpConfig | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.config = config or ExpansionHttpConfig()
        self._transport = transport
        self.gate: ProviderGate | None = None

    @abstractmethod
    async def fetch_postings(
        self, board_id: str, company_name: str
    ) -> tuple[list[RawPosting], int]:
        """Return (postings, pages_fetched) with bounded pagination."""

    async def _get_json(self, url: str) -> object:
        validate_expansion_host(url)
        headers = {"User-Agent": self.config.user_agent, "Accept": "application/json"}
        async with httpx.AsyncClient(
            timeout=self.config.timeout_seconds,
            headers=headers,
            transport=self._transport,
            follow_redirects=False,
        ) as client:
            for attempt in range(self.config.max_retries + 1):
                try:
                    response = (
                        await self.gate.get(client, url) if self.gate else await client.get(url)
                    )
                    if response.status_code == 429:
                        retry_after = retry_delay(response.headers.get("Retry-After"))
                        if attempt < self.config.max_retries and retry_after <= 5:
                            await asyncio.sleep(retry_after)
                            continue
                        raise ConnectorError("rate_limited", "HTTP 429 rate limit exceeded")
                    if response.status_code == 404:
                        raise ConnectorError("not_found", f"Board not found (404): {url}")
                    if response.status_code >= 500:
                        if attempt < self.config.max_retries:
                            await asyncio.sleep(self.config.backoff_base_seconds * (2**attempt))
                            continue
                        raise ConnectorError("upstream_error", f"HTTP {response.status_code}")
                    response.raise_for_status()
                    return response.json()
                except httpx.TimeoutException as exc:
                    if attempt < self.config.max_retries:
                        await asyncio.sleep(self.config.backoff_base_seconds * (2**attempt))
                        continue
                    raise ConnectorError("timeout", redact_sensitive(str(exc))) from exc
                except httpx.HTTPError as exc:
                    if attempt < self.config.max_retries:
                        await asyncio.sleep(self.config.backoff_base_seconds * (2**attempt))
                        continue
                    raise ConnectorError("http_error", redact_sensitive(str(exc))) from exc
                except ValueError as exc:
                    raise ConnectorError("invalid_json", f"Invalid JSON payload: {exc}") from exc

        raise ConnectorError("unknown_error", "Exhausted retries")
