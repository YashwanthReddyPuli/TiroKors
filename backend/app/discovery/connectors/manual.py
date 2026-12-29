"""Manual opportunity import adapter (no arbitrary URL fetching)."""

from __future__ import annotations

import hashlib

from app.discovery.schemas import ManualImportPayload, RawPosting


class ManualConnector:
    """Normalizes owner-submitted manual opportunity imports without outbound HTTP calls."""

    provider = "manual"

    def build_raw_posting(self, payload: ManualImportPayload) -> RawPosting:
        apply_str = str(payload.apply_url) if payload.apply_url else None
        source_str = str(payload.source_url) if payload.source_url else apply_str
        fingerprint_seed = f"{payload.company.lower()}|{payload.title.lower()}|{apply_str or ''}"
        external_id = f"manual-{hashlib.sha256(fingerprint_seed.encode('utf-8')).hexdigest()[:16]}"

        return RawPosting(
            external_id=external_id,
            title=payload.title.strip(),
            company=payload.company.strip(),
            location=payload.location.strip() if payload.location else None,
            work_mode_hint=payload.work_mode,
            employment_type="Internship",
            description=payload.description,
            apply_url=apply_str,
            source_url=source_str,
            source_name="Manual Import",
            source_provider=self.provider,
            source_key="manual-import",
            posted_at=payload.posted_at,
            deadline=payload.deadline,
            academic_requirements=payload.academic_requirements,
            host_type=payload.host_type,
            raw_metadata={
                "stipend_min": payload.stipend_min,
                "stipend_max": payload.stipend_max,
                "currency": payload.currency,
                "stipend_period": payload.stipend_period,
                "eligibility": payload.eligibility,
            },
        )
