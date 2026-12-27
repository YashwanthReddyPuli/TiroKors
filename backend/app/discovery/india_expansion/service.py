"""Source-isolated execution service for India-focused expansion adapters."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import httpx

from app.discovery.base import ConnectorConfig, ConnectorError
from app.discovery.connectors import AshbyConnector, GreenhouseConnector, LeverConnector
from app.discovery.deduplication import deduplicate_opportunities
from app.discovery.eligibility import evaluate_india_eligibility
from app.discovery.filters import classify_role_category, is_internship_posting
from app.discovery.india_expansion.base import ExpansionHttpConfig
from app.discovery.india_expansion.manifest import INDIA_EXPANSION_MANIFEST
from app.discovery.india_expansion.schemas import (
    AdapterHealthReport,
    ExpandedSourceMetadata,
    ExpansionRunReport,
)
from app.discovery.india_expansion.smartrecruiters import SmartRecruitersAdapter
from app.discovery.normalizer import normalize_posting
from app.discovery.schemas import NormalizedOpportunity, RawPosting


class IndiaExpansionService:
    """Runs bounded discovery across verified India-hiring public ATS boards."""

    def __init__(
        self,
        manifest: list[ExpandedSourceMetadata] | None = None,
        config: ExpansionHttpConfig | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.manifest = manifest if manifest is not None else INDIA_EXPANSION_MANIFEST
        self.config = config or ExpansionHttpConfig()
        base_cfg = ConnectorConfig(
            timeout_seconds=self.config.timeout_seconds,
            max_retries=self.config.max_retries,
            backoff_base_seconds=self.config.backoff_base_seconds,
            max_concurrency=self.config.max_concurrency,
        )
        self._legacy_connectors = {
            "greenhouse": GreenhouseConnector(config=base_cfg, transport=transport),
            "lever": LeverConnector(config=base_cfg, transport=transport),
            "ashby": AshbyConnector(config=base_cfg, transport=transport),
        }
        self._smartrecruiters = SmartRecruitersAdapter(config=self.config, transport=transport)

    async def _fetch_source(
        self, entry: ExpandedSourceMetadata
    ) -> tuple[list[RawPosting], int]:
        if entry.source_type == "smartrecruiters":
            return await self._smartrecruiters.fetch_postings(
                entry.verified_board_id, entry.company_name
            )
        connector = self._legacy_connectors[entry.source_type]
        postings = await connector.fetch_postings(entry.verified_board_id, entry.company_name)
        return postings, 1

    async def run(self) -> tuple[ExpansionRunReport, list[NormalizedOpportunity]]:
        semaphore = asyncio.Semaphore(self.config.max_concurrency)
        enabled_entries = [e for e in self.manifest if e.enabled and e.connector_status == "verified"]

        total_raw = 0
        total_internships = 0
        succeeded = 0
        failed = 0
        health_reports: list[AdapterHealthReport] = []
        eligible_items: list[NormalizedOpportunity] = []

        async def _process(entry: ExpandedSourceMetadata) -> None:
            nonlocal total_raw, total_internships, succeeded, failed
            async with semaphore:
                try:
                    raw_list, pages = await self._fetch_source(entry)
                except ConnectorError as exc:
                    failed += 1
                    health_reports.append(
                        AdapterHealthReport(
                            source_type=entry.source_type,
                            verified_board_id=entry.verified_board_id,
                            company_name=entry.company_name,
                            status="degraded",
                            error_type=exc.error_type,
                            error_message=exc.message,
                        )
                    )
                    return
                except Exception as exc:
                    failed += 1
                    health_reports.append(
                        AdapterHealthReport(
                            source_type=entry.source_type,
                            verified_board_id=entry.verified_board_id,
                            company_name=entry.company_name,
                            status="degraded",
                            error_type="unexpected_error",
                            error_message=str(exc),
                        )
                    )
                    return

            succeeded += 1
            total_raw += len(raw_list)
            source_eligible = 0
            for raw in raw_list:
                if not is_internship_posting(raw.title, raw.employment_type, raw.description):
                    continue
                total_internships += 1
                norm = normalize_posting(raw)
                cat = classify_role_category(norm)
                if cat is None:
                    continue
                norm.role_category = cat
                elig_status, elig_reason, cc = evaluate_india_eligibility(norm)
                norm.eligibility_status = elig_status
                norm.eligibility_reason = elig_reason
                norm.country_code = cc
                if elig_status == "eligible":
                    source_eligible += 1
                    eligible_items.append(norm)

            health_reports.append(
                AdapterHealthReport(
                    source_type=entry.source_type,
                    verified_board_id=entry.verified_board_id,
                    company_name=entry.company_name,
                    status="operational",
                    pages_fetched=pages,
                    raw_fetched=len(raw_list),
                    india_eligible_count=source_eligible,
                    last_success_at=datetime.now(UTC),
                )
            )

        await asyncio.gather(*(_process(e) for e in enabled_entries))
        deduped, _, _, deduped_count = deduplicate_opportunities([], eligible_items)

        report = ExpansionRunReport(
            sources_checked=len(enabled_entries),
            sources_succeeded=succeeded,
            sources_failed=failed,
            total_raw_fetched=total_raw,
            total_internships=total_internships,
            total_india_eligible=len(deduped),
            deduplicated_count=deduped_count,
            source_health=health_reports,
        )
        return report, deduped
