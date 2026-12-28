"""Bounded performance and mocked failure-recovery tests."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import httpx
import pytest

QA_DIR = Path(__file__).resolve().parent
BACKEND_ROOT = QA_DIR.parents[1] / "backend"
for p in (str(QA_DIR), str(BACKEND_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.discovery.base import ConnectorConfig, ConnectorError
from app.discovery.connectors import GreenhouseConnector
from app.discovery.deduplication import deduplicate_opportunities
from app.discovery.normalizer import normalize_posting

from benchmark import run_benchmarks
from datasets import generate_synthetic_postings


def test_benchmark_suite_completes_across_100_1000_and_10000_items():
    results = run_benchmarks()
    assert results["opportunities_100"]["dataset_size"] == 100
    assert results["opportunities_1000"]["dataset_size"] == 1000
    assert results["opportunities_10000"]["dataset_size"] == 10000
    assert results["opportunities_10000"]["normalize"]["throughput_items_per_sec"] > 0


def test_failure_recovery_timeout_ratelimit_503_malformed_and_dedupe():
    async def _run() -> None:
        # 1. Mocked timeout
        def timeout_handler(req: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("Simulated read timeout")

        gh_timeout = GreenhouseConnector(
            config=ConnectorConfig(max_retries=1, backoff_base_seconds=0.0),
            transport=httpx.MockTransport(timeout_handler),
        )
        with pytest.raises(ConnectorError) as exc_to:
            await gh_timeout.fetch_postings("demo", "Demo")
        assert exc_to.value.error_type == "timeout"

        # 2. Mocked 429 rate limit followed by 200 recovery
        attempts = {"n": 0}

        def rl_handler(req: httpx.Request) -> httpx.Response:
            attempts["n"] += 1
            if attempts["n"] == 1:
                return httpx.Response(429, headers={"Retry-After": "0"})
            return httpx.Response(200, json={"jobs": []})

        gh_rl = GreenhouseConnector(
            config=ConnectorConfig(max_retries=1, backoff_base_seconds=0.0),
            transport=httpx.MockTransport(rl_handler),
        )
        assert await gh_rl.fetch_postings("demo", "Demo") == []

        # 3. Temporary 503 unavailability followed by 200 recovery
        attempts["n"] = 0

        def unavail_handler(req: httpx.Request) -> httpx.Response:
            attempts["n"] += 1
            if attempts["n"] == 1:
                return httpx.Response(503)
            return httpx.Response(200, json={"jobs": []})

        gh_unavail = GreenhouseConnector(
            config=ConnectorConfig(max_retries=1, backoff_base_seconds=0.0),
            transport=httpx.MockTransport(unavail_handler),
        )
        assert await gh_unavail.fetch_postings("demo", "Demo") == []

        # 4. Malformed connector response
        gh_bad = GreenhouseConnector(
            config=ConnectorConfig(max_retries=0),
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"bad": True})),
        )
        with pytest.raises(ConnectorError) as exc_bad:
            await gh_bad.fetch_postings("demo", "Demo")
        assert exc_bad.value.error_type == "invalid_payload"

    asyncio.run(_run())

    # 5. Duplicate task / repeat normalization idempotency
    items = [normalize_posting(p) for p in generate_synthetic_postings(50)]
    merged1, created1, _, _ = deduplicate_opportunities([], items)
    merged2, created2, _, deduped2 = deduplicate_opportunities(merged1, items)
    assert created1 == 50
    assert created2 == 0
    assert deduped2 == 50
    assert len(merged2) == 50
