# 03 — Internship Discovery & Manual Imports

## Discovery Workflow
```mermaid
flowchart LR
  S["Verified ATS Boards"] --> F["Internship & AI/Data Filters"]
  M["Manual import"] --> E
  F --> E["India Eligibility Check"]
  E --> D["Deduplicate & Save"]
```

## Running Discovery
1. Open **Discover** (default landing page).
2. Click **Run discovery** in the topbar.
3. TiroKors enqueues a background discovery task across **verified** public ATS boards (Greenhouse, Lever, Ashby, SmartRecruiters).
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

## How automatic screening works

A target role must match the title. The default list covers AI, ML, data science, data analytics, agentic AI and generative AI. Add a custom job phrase under Target roles to broaden the search. A general software role with AI only in the description can be missed. Exclusions also check the description.

Listings need India evidence or explicit worldwide eligibility. Ambiguous remote listings stay out. Leave **India** in preferred locations to consider all eligible cities. Remove it to narrow to the cities listed. Include keywords match any one term. Required skills must all occur. Preferred skills do not exclude listings.

A positive stipend floor requires a known monthly or yearly INR amount. For a range, the lower bound must qualify. Screening affects new runs only. Review older saved listings yourself. Manual imports remain available independently of these filters.
