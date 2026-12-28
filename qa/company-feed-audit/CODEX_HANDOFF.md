# Codex Integration Handoff — TK-21 + TK-23

**Audit artifact branch:** `qa/company-feed-audit` (based on `origin/feat/workspace-refinement` at `6ce1532`)  
**Preserved AGY UI fix branch:** `fix/workspace-refinement-ui` at `feaebd5469a6fc6c15c19641b5b050161845d9ed` (do not overwrite).

## 1. Ready-to-Integrate Boards (`51` Verified)

Consume [company_manifest.json](company_manifest.json) (filter `classification == "VERIFIED"`) or [verified_companies.csv](verified_companies.csv):

- **Greenhouse (`23` new):** `cloudsek`, `enterpret`, `formaaiinc3`, `singlestore`, `bayasystems`, `doordashindia`, `purestorage`, `graphcore`, `knowbe4`, `lynxanalytics`, `project44`, `Sigmoid`, `sitimecorporation`, `trgscreen`, `groww`, `airbnb`, `roblox`, `wizinc`, `harnessinc`, `canonical`, `netskope`, `yugabyte`, `launchdarkly`.
- **Ashby (`10` new):** `bureau`, `Meraki-Labs`, `nexus-cognitive`, `aiprise`, `ema`, `lgads`, `snowflake`, `tekion`, `qlub`, `apollo`.
- **Lever (`6` new):** `merklescience`, `aeratechnology`, `brillio-2`, `mindtickle`, `trackmind`, `Zadara`.
- **SmartRecruiters (`12` new):** `carousellgroup`, `Eurofins`, `IntegriChain1`, `nagarro1`, `NielsenIQ`, `Onedirect1`, `PHONEPELIMITED`, `SopraSteria1`, `SyngentaGroup`, `T-SystemsICTIndiaPvtLtd1`, `WesternDigital`, `Grab`.

## 2. Connector & Registry Requirements

1. **SmartRecruiters connector wiring (`12` new + `3` existing):**
   - `SmartRecruitersAdapter` already exists in `backend/app/discovery/india_expansion/smartrecruiters.py` (`GET https://api.smartrecruiters.com/v1/companies/{board_id}/postings?country=in&limit=100&offset=0`), enforcing `EXPANSION_ALLOWED_HOSTS`, `max_pages`, and bounded detail fetches.
   - Ensure `DiscoveryService._connectors` in `backend/app/discovery/service.py` routes `provider == "smartrecruiters"` through `SmartRecruitersAdapter` with `max_pages <= 5`, `timeout_seconds >= 15`, and detail fetches strictly limited to internship-candidate titles (avoid fetching descriptions for all `200+` Eurofins/Nagarro/PhonePe postings).
2. **Large-board latency & rate-limit politeness:**
   - `purestorage` (`457` jobs), `snowflake` (`397` jobs), `canonical` (`319` jobs), `roblox` (`254` jobs), `sitimecorporation` (`224` jobs), `Eurofins` (`200+` jobs), `brillio-2` (`194` jobs), `PHONEPELIMITED` (`185` jobs), and `nagarro1` (`182` jobs) should use staggered scheduling / low per-host concurrency (`<= 2` concurrent SmartRecruiters requests, `>= 250ms` spacing) to avoid timeouts.
3. **Deduplication & cleanup:**
   - Key uniqueness strictly on `(provider, external_key.casefold())`.
   - Supersede stale unverified `greenhouse:phonepeindia` (`404`) with verified `smartrecruiters:PHONEPELIMITED`.
   - Keep `greenhouse:postman` (`404`) and `greenhouse:coursera` (`404`) disabled.
   - Keep the `14` `HOLD` sources (including `Amazon`, `Microsoft`, `Google`, `Adobe`, `NVIDIA`, `Intel`, `Qualcomm`, `AMD`) out of automated polling; route them through owner-configured Gmail job alerts (`TiroKors/Jobs`) or Manual Import.

## 3. Reproducibility & Tests

```powershell
# Offline regression & schema tests (no network calls)
D:\TiroKors\backend\.venv\Scripts\python.exe -m pytest qa/company-feed-audit/test_audit_companies.py

# Offline catalog & duplicate check
D:\TiroKors\backend\.venv\Scripts\python.exe qa/company-feed-audit/audit_companies.py --offline

# Bounded live re-verification (rate-limited, read-only)
D:\TiroKors\backend\.venv\Scripts\python.exe qa/company-feed-audit/audit_companies.py --live
```
