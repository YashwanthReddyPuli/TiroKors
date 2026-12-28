"""Base connector interface, safe HTTP client, rate-limit handling, and log redaction."""

from __future__ import annotations

import asyncio
import logging
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from app.discovery.pacing import ProviderGate, retry_delay
from app.discovery.schemas import RawPosting

logger = logging.getLogger("tirokors.discovery")

ALLOWED_ATS_HOSTS: frozenset[str] = frozenset(
    {
        "boards-api.greenhouse.io",
        "api.lever.co",
        "api.ashbyhq.com",
    }
)

_SENSITIVE_PATTERN = re.compile(
    r"(?i)(api[_-]?key|token|secret|password|authorization|bearer)\s*[:=]\s*([^\s,;]+)"
)


def redact_sensitive(text: str) -> str:
    """Redact potential credentials or tokens before logging."""
    return _SENSITIVE_PATTERN.sub(r"\1=[REDACTED]", text)


def validate_allowed_host(url: str, allowed_hosts: frozenset[str] = ALLOWED_ATS_HOSTS) -> str:
    """Enforce SSRF protection by restricting outbound HTTP requests to validated ATS hosts."""
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError(f"Disallowed URL scheme or missing host: {url}")
    if parsed.hostname.lower() not in allowed_hosts:
        raise ValueError(f"Host '{parsed.hostname}' is not in the approved connector allowlist")
    return url


@dataclass(frozen=True)
class ConnectorConfig:
    """Runtime configuration for a discovery connector."""

    timeout_seconds: float = 12.0
    max_retries: int = 2
    backoff_base_seconds: float = 0.5
    max_concurrency: int = 5
    user_agent: str = "TiroKors/1.0.0-rc.1 (+https://github.com/YashwanthReddyPuli/TiroKors)"


class ConnectorError(Exception):
    """Structured error raised when a connector fails to fetch postings."""

    def __init__(self, error_type: str, message: str) -> None:
        self.error_type = error_type
        self.message = redact_sensitive(message)
        super().__init__(self.message)


class BaseConnector(ABC):
    """Abstract base class for permitted job-board connectors."""

    provider: str

    def __init__(
        self,
        config: ConnectorConfig | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.config = config or ConnectorConfig()
        self._transport = transport
        self.gate: ProviderGate | None = None

    @abstractmethod
    async def fetch_postings(self, external_key: str, display_name: str) -> list[RawPosting]:
        """Fetch raw postings for the given board/company key."""

    async def _get_json(self, url: str) -> object:
        """Perform a rate-limited, retried HTTPS GET against an allowlisted host."""
        validate_allowed_host(url)
        headers = {
            "User-Agent": self.config.user_agent,
            "Accept": "application/json",
        }
        last_exc: Exception | None = None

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
                        raise ConnectorError("not_found", f"Board not found (404) at {url}")
                    if response.status_code >= 500:
                        if attempt < self.config.max_retries:
                            await asyncio.sleep(self.config.backoff_base_seconds * (2**attempt))
                            continue
                        raise ConnectorError(
                            "upstream_error", f"Upstream HTTP {response.status_code}"
                        )
                    response.raise_for_status()
                    return response.json()
                except httpx.TimeoutException as exc:
                    last_exc = exc
                    if attempt < self.config.max_retries:
                        await asyncio.sleep(self.config.backoff_base_seconds * (2**attempt))
                        continue
                    raise ConnectorError("timeout", f"Request timed out: {exc}") from exc
                except httpx.HTTPError as exc:
                    last_exc = exc
                    if attempt < self.config.max_retries:
                        await asyncio.sleep(self.config.backoff_base_seconds * (2**attempt))
                        continue
                    raise ConnectorError("http_error", f"HTTP error: {exc}") from exc

        raise ConnectorError("unknown_error", f"Failed after retries: {last_exc}")
