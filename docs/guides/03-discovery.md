# 03 — Internship Discovery & Manual Imports

## Discovery Workflow
```mermaid
flowchart LR
  S["Verified ATS Boards"] --> F["Internship and role filters"]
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
- **Unsupported:** Restricted portals (LinkedIn, Internshala, Naukri, Indeed, Wellfound, Unstop, Foundit, Cutshort, Hirist) — never scraped automatically.

## Manual Opportunity Import
For postings from unsupported portals:
1. Click **+ Import**.
2. Fill **Role title \***, **Company \***, **Location**, **Application URL** (optional), and **Description**.
3. Click **Import listing**. Repeat imports of the same listing are deduplicated.

## Choose what to discover

New profiles start with **CS only**. This preset covers 62 categories including software, data, AI, cybersecurity, cloud, embedded systems and quant development. General product management, business analysis, design, technical writing, developer relations, pre-sales, support, quant research, finance and trading remain available separately.

Existing profiles keep their preferences. Choose **Settings → CS only → Save preferences** for future searches. Use **Discover → Role category → CS only** to filter older listings without deleting anything. Choose **All CS + Quant** for all 72 roles.

- Choose **AI & Data** or **Quant only** for a narrower preset. Each preset replaces the current role selection. Add any custom phrases afterwards.
- Open **Customize roles** to select individual roles or whole groups. For example, clear roles, select the Cybersecurity group and add IoT and Firmware under Systems & Emerging Tech.
- Choose one or more work modes. Remote includes online and work from home. Hybrid and on-site are separate. With all three selected, listings without a stated mode are included. A city alone is insufficient evidence of on-site work. Old items can retain earlier labels.
- Save preferences. Active searches use the preferences read when the worker started that search.

## Filter existing listings

On **Discover**, use **All roles** to select one group or one role, then combine it with **Work mode**, text search and source. For example, select **IoT** and **Remote / online**. Choose **Unspecified** to review opportunities without a known mode. Clear filters to see the inbox again. These controls do not fetch new listings.

A listing has one primary label but can appear under several filters. An IoT Firmware Intern title matches IoT and Firmware. Custom phrases and built-in aliases use title evidence, so unusual job titles can be missed. A company profile mentioning AI alone cannot qualify a job for AI search.

## Eligibility and pay

Listings need India evidence or explicit worldwide eligibility. Ambiguous remote listings stay out. Leave **India** in preferred locations to consider all eligible cities. Remove it to narrow to the cities listed. Include keywords match any one term. Required skills must all occur. Preferred skills do not exclude listings.

A positive stipend floor requires a known monthly or yearly INR amount. For a range, the lower bound must qualify. Screening affects new runs only. Review older saved listings yourself. Manual imports remain available independently of these filters.

## Review results

Choose **Preferred skills first** in Discover to prioritize listings mentioning skills saved in Settings. A required skill excludes nonmatches. An optional duration filter accepts a comma-separated list of whole months. A posting offering 3–6 months matches any month in that range. Unknown lengths do not qualify when the filter is active.

Open Sources and expand **Why listings were filtered** for counts. The [SmartRecruiters posting API](https://developers.smartrecruiters.com/docs/endpoints) is queried by country before pagination. At most 12 individual posting descriptions per board are requested for likely matches. If details are missing the source shows a warning. Some results may lack skills or pay data.

**Check listing** highlights possible fee requests, sensitive information requests, suspicious links or messaging-only recruitment. Check the employer’s careers page independently. These are local text checks and can be wrong. No warning does not guarantee legitimacy. A changed destination host is flagged in Applications. If the warning set changes before approval, review and save the draft again.

### Board coverage

The [December 28 check](https://github.com/YashwanthReddyPuli/TiroKors/actions/runs/52236708771) queried 126 verified feeds successfully and found eight eligible listings. This is a historical sample. Enterpret was removed after the company moved its job board. Open Sources for current results.

### Earlier audits

The December 27, 2026 expansion includes 17 of the 21 feeds in [TK-14 evidence](https://github.com/YashwanthReddyPuli/TiroKors/blob/6fec777dec6f8adce17a3aa9478c7ede866132f6/qa/india-source-evidence/evidence.json). Dropbox, Block, Braze and Prosus had no India postings in the sample and remain excluded. The 147 India postings were across all seniority levels. None passed the internship filter in that sample. Check Sources for current results.

The [CS feed audit](https://github.com/YashwanthReddyPuli/TiroKors/actions/runs/52131967743) checked 18 additional boards on December 27, 2026. Five returned India internships in the CS preset. Interview Kickstart, Drivetrain, Wayground, Greenland Investment Management and Instawork brought the enabled total to 76 at that point. A returned listing does not guarantee applications are still open.

### Academic and government opportunities

Settings → Matching includes an optional academic profile. Academic eligibility is separate from geographic eligibility and resume match. It evaluates explicit structured requirements against your degree, branch, graduation year, semester, CGPA and availability. Missing or incomplete evidence stays Needs review. Explicit mismatches suppress automatic match alerts. Use More filters to select academic status and host type; unknown host types are never assumed to be government. Urgency and match sorts deadlines within three and seven days ahead of other listings, then uses resume score. Expired active listings are omitted from the default inbox.

AICTE's public anonymous frontend JSON catalogue was observed live on 29 December 2026. The experimental adapter is enabled by default. Set `AICTE_PUBLIC_DISCOVERY=0` to disable it. Scheduled discovery still requires `AUTO_DISCOVERY=1`. AICTE requires an explicit monthly INR stipend of at least ₹5,000. For ranges, the lower bound must qualify. Unpaid, unknown and non-monthly offers are excluded. Higher user minimums still apply to new searches. Other sources keep their existing rules. Choose Remote in work modes. In role settings, select **Use 23 AI and web skills** to populate the editable AICTE skills filter. Save and run discovery. The portal matches any of these skills. Required skills still apply separately and must all match. Leave AICTE skills blank for broader coverage. The first search after filter changes scans matching pages. **Full sync** repeats that scan. Regular refreshes check the newest page and two rotating older pages. Check Sources for errors or partial coverage. Authenticated AICTE alert messages in the existing opt-in Gmail job label can also be processed if they contain recognizable cards and official posting URLs; native alert availability is unverified. See [access investigation](../AICTE-access.md).
