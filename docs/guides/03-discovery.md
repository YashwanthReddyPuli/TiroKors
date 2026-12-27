# 03 — Internship Discovery & Manual Imports

## Discovery Workflow
```mermaid
flowchart LR
  S["Verified ATS Boards"] --> F["Internship & AI/Data Filters"]
  M["Manual Import (+ Import)"] --> F
  F --> E["India Eligibility Check"]
  E --> D["Deduplicate & Save"]
```

## Running Discovery
1. Open **Discover** (default landing page).
2. Click **Run discovery** in the topbar.
3. TiroKors enqueues a background discovery task across **verified** public ATS boards (Greenhouse, Lever, Ashby).
4. Use **Search**, **Role**, **Work mode**, **Source**, **Status** (`Active` / `Saved` / `Dismissed`), and **India-eligible** filters to narrow results.

## Inspecting Source Health
Click **Sources (...)** in the topbar to open the **Source health** drawer. Sources are grouped honestly:
- **Verified:** Public documented ATS feeds actively queried.
- **Unverified:** Company board tokens requiring live validation before enabling.
- **Manual only:** Owner-supplied imports.
- **Unsupported:** Restricted portals (LinkedIn, Internshala, Naukri, Indeed, Wellfound, Unstop, Foundit, Cutshort, Hirist, AICTE) — never scraped automatically.

## Manual Opportunity Import
For postings from unsupported portals:
1. Click **+ Import**.
2. Fill **Role title \***, **Company \***, **Location**, **Application URL** (optional), and **Description**.
3. Click **Import listing**. Repeat imports of the same listing are deduplicated.
