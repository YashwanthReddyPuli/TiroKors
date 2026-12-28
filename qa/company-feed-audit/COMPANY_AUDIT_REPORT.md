# Company Discovery Expansion & Verification Report (TK-21 + TK-23)

**Audit date (UTC):** `2026-12-28`  
**Base branch:** `origin/feat/workspace-refinement` (`6ce15327dc37956ac507c4f5e78ac64f5bd0401e`)  
**Preserved AGY UI branch:** `fix/workspace-refinement-ui` (`feaebd5469a6fc6c15c19641b5b050161845d9ed`) — untouched.

## 1. Executive Summary

- **Baseline enabled ATS boards in registry:** `76` (`44` Greenhouse, `18` Ashby, `11` Lever, `3` SmartRecruiters; plus `1` `manual-import`).
- **Audited candidates in this pass:** `68` (`44` from `TiroKors-Discovery-Plan.xlsx`, `16` additional India-hiring ATS employers, and `8` Big Tech portals).
- **Newly `VERIFIED` boards:** `51` (`10` from Spreadsheet Queue 1, `27` from Spreadsheet Queue 2, and `14` from additional research).
- **Total unique verified employers:** `76 + 51 = 127` (within the `100–150` target).
- **`HOLD`:** `14` (`6` live ATS feeds with `0` active or `0` India postings right now + `8` Big Tech Workday/proprietary portals).
- **`REJECTED`:** `3` (`coursera`, `postman`, `amplitude` returned HTTP `404` on Greenhouse).

## 2. Newly Verified Coverage by Provider

| ATS Provider | Existing Enabled | Newly Verified | Combined Verified | Documented Public Read Endpoint |
|---|---:|---:|---:|---|
| Greenhouse | 44 | 23 | 67 | `GET https://boards-api.greenhouse.io/v1/boards/{board_id}/jobs?content=true` |
| Ashby | 18 | 10 | 28 | `GET https://api.ashbyhq.com/posting-api/job-board/{board_id}?includeCompensation=true` |
| Lever | 11 | 6 | 17 | `GET https://api.lever.co/v0/postings/{board_id}?mode=json` |
| SmartRecruiters | 3 | 12 | 15 | `GET https://api.smartrecruiters.com/v1/companies/{board_id}/postings?country=in&limit=100&offset=0` |
| **Total** | **76** | **51** | **127** | Public read-only JSON feeds only |

All `51` newly verified boards are listed with full 12-field provenance in [company_manifest.json](company_manifest.json) and [verified_companies.csv](verified_companies.csv).

## 3. Spreadsheet 44 Validation Results

- **Queue 1 (`1 · Internship lead`, 11 candidates):**
  - `10 VERIFIED`: `Bureau`, `Carousell Group`, `CloudSEK`, `Enterpret` (`2` live India CS internships: `[Backend, Onsite] Software Engineering Intern`, `Machine Learning Intern`), `Eurofins`, `Forma.ai`, `Meraki Labs`, `Merkle Science`, `Nexus One`, `SingleStore`.
  - `1 HOLD`: `Emergence Software` (`ashby:emergence`) — `3` active postings, `0` India-eligible roles currently.
- **Queue 2 (`2 · Validate`, 33 candidates):**
  - `27 VERIFIED`: `Aera Technology`, `AiPrise`, `Baya Systems`, `Brillio`, `DoorDash India`, `Ema`, `Everpure (Pure Storage)`, `Graphcore`, `IntegriChain`, `KnowBe4`, `LG Ad Solutions`, `Lynx Analytics`, `Mindtickle`, `Nagarro`, `NielsenIQ`, `Onedirect`, `PhonePe` (`smartrecruiters:PHONEPELIMITED`), `project44`, `Sigmoid`, `SiTime`, `Sopra Steria`, `Syngenta Group`, `T-Systems ICT India`, `Trackmind`, `TRG Screen`, `Western Digital`, `Zadara`.
  - `4 HOLD`: `Grafana Labs` (`97` raw, `0` India currently), `JobTwine` (`0` active), `ScienceLogic` (`0` active), `ServiceNow` (`0` active India postings via SmartRecruiters).
  - `2 REJECTED`: `Coursera` (`greenhouse:coursera` -> `404`), `Postman` (`greenhouse:postman` -> `404`).

## 4. Additional Researched India Employers (16 Audited)

- **`14 VERIFIED` across AI/ML, Cybersecurity, Cloud/DevOps, Data, Fintech, and Global Engineering:**
  - `Groww` (`greenhouse:groww`, `8` India)
  - `Airbnb` (`greenhouse:airbnb`, `2` India)
  - `Roblox` (`greenhouse:roblox`, `17` India)
  - `Snowflake` (`ashby:snowflake`, `10` India)
  - `Wiz` (`greenhouse:wizinc`, `10` India)
  - `Harness` (`greenhouse:harnessinc`, `7` India)
  - `Canonical` (`greenhouse:canonical`, `1` India)
  - `Tekion` (`ashby:tekion`, `20` India — note: `lever:tekion` returned `404`)
  - `Grab` (`smartrecruiters:Grab`, `10` India)
  - `qlub` (`ashby:qlub`, `5` India)
  - `Netskope` (`greenhouse:netskope`, `14` India)
  - `Yugabyte` (`greenhouse:yugabyte`, `5` India)
  - `LaunchDarkly` (`greenhouse:launchdarkly`, `4` India)
  - `Apollo.io` (`ashby:apollo`, `4` India)
- **`1 HOLD`:** `PagerDuty` (`greenhouse:pagerduty`, `47` raw, `0` India currently).
- **`1 REJECTED`:** `Amplitude` (`greenhouse:amplitude`, HTTP `404`).

## 5. Individual Big Tech Portal Investigation (All `HOLD`)

None of the `8` major proprietary/Workday portals publish a documented public read-only job-board REST API with automation permission for third-party aggregators:

| Employer | Official Careers URL | Platform | `robots.txt` Check (`2026-12-28`) | Recommended Access Method |
|---|---|---|---|---|
| Amazon | `https://www.amazon.jobs/` | Proprietary portal | `200` (disallows `/internal` paths & aggressive bots) | Official Amazon Jobs alerts -> Gmail `TiroKors/Jobs` or Manual Import |
| Microsoft | `https://careers.microsoft.com/` | Proprietary Action Center | `200` | Official Microsoft Talent Network alerts -> Gmail or Manual Import |
| Google | `https://www.google.com/about/careers/applications/` | Proprietary frontend | `404` on `/applications/robots.txt` | Job alert emails or Manual Import |
| Adobe | `https://www.adobe.com/careers.html` | Workday enterprise portal | `200` | Official job alerts or Manual Import (no Workday XHR scraping) |
| NVIDIA | `https://www.nvidia.com/en-us/about-nvidia/careers/` | Workday (`nvidia.wd5.myworkdayjobs.com`) | `200` | Official job alerts or Manual Import |
| Intel | `https://jobs.intel.com/` | Workday (`intel.wd1.myworkdayjobs.com`) | `429` rate-limited on single check | Official job alerts or Manual Import |
| Qualcomm | `https://www.qualcomm.com/company/careers` | Workday / enterprise portal | `200` | Official job alerts or Manual Import |
| AMD | `https://www.amd.com/en/corporate/careers.html` | Workday / enterprise portal | `200` | Official job alerts or Manual Import |

## 6. Duplicate & Alias Findings

- **Zero high-severity duplicates** against the `76` existing enabled ATS boards.
- **PhonePe:** Registry previously held unverified `greenhouse:phonepeindia` (`404`). Replaced cleanly with verified `smartrecruiters:PHONEPELIMITED` (`185` India postings).
- **Postman:** Existing registry has unverified `greenhouse:postman` (`enabled=False`), confirmed `404`; remains rejected/disabled.
- **Pure Storage / Everpure:** Rebrand alias (`purestorage` on Greenhouse) is unique and non-conflicting.
- **Tekion:** `lever:tekion` returned `404`; verified board is `ashby:tekion`.
