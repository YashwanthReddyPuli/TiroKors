# India-Focused Source Expansion (`backend/app/discovery/india_expansion`)

Additive discovery adapter package and live-verified 26-board India-hiring manifest (verified `2026-12-27`).

## Integration Instructions for Codex
1. **Host allowlist (`backend/app/discovery/base.py`):** Add `"api.smartrecruiters.com"` to `ALLOWED_ATS_HOSTS`.
2. **Connector wiring (`backend/app/discovery/service.py`):** Register `SmartRecruitersAdapter` (or adapt `fetch_postings` signature) for `provider == "smartrecruiters"`.
3. **Registry merge (`backend/app/discovery/registry.py`):** Import `to_source_capabilities` from `app.discovery.india_expansion` and merge into `COMPANY_ATS_CATALOG` (deduplicating on `(provider, external_key)`, noting `sarvam` moved from Greenhouse to Ashby `sarvam` and `cred`/`meesho` on Lever are now verified).

## Unsupported Platforms (Manual Import / Official Alerts Only)
LinkedIn, Internshala, Naukri, Indeed, Wellfound, Unstop, Foundit, Cutshort, Hirist, and AICTE remain `unsupported` for automated scraping due to authentication/ToS/anti-bot restrictions; use manual import or email alert ingestion.
