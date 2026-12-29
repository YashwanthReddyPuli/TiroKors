# AICTE access investigation · 2026-12-29

## Live anonymous observations

- `robots.txt` returned HTTP 200 with `Allow: /` for all user agents. The sitemap lists site routes, not a documented vacancy feed.
- The initial browse and detail HTML are client-rendered shells; neither supplied a complete listing dataset or usable embedded JobPosting JSON.
- An anonymous Chromium session rendered the public browse page. Its ordinary Fetch/XHR request was `GET /api/v1/catalogue/internships?q=AI&sort=best&page=1&pageSize=12`. The response contained 12 cards, 455 matching records and 38 pages. The query also matched non-CS titles (e.g. marketing); local role screening is essential.
- Two small direct anonymous GETs, without copied cookies, auth headers or tokens, confirmed the same JSON endpoint and the `sort=newest&page=1&pageSize=12` variant. The latter returned 12 cards, 1,176 total records and 98 pages. Counts are a point-in-time observation, not guaranteed.
- The public client links to `/internships/{id}`. Observed ID prefixes include `1-INTERNSHIP_` and `1-INTERNSHIPGOV_`. The response contains title, organization, category, location, state, mode, duration, stipend, skills, dates, flattened eligibility labels and open status. Eligibility is often absent or ambiguous. The source is not inherently government employment: Corporate, MSME, NGO, Government, TULIP and CDAC categories were observed.
- No account, login, challenge, form submission or student data was accessed. No raw live listing snapshots are included in this repo.
- [Terms](https://internship.aicte-india.org/terms-and-conditions) prohibit unauthorized access, interference and automated collection of other users' data. Robots allowance and successful anonymous access alone do not establish an officially supported API or permission for ongoing retrieval/redistribution. The endpoint is undocumented; no supported API/feed has been confirmed.

## Experimental connector

The experimental public catalogue is enabled by default on manual and scheduled discovery runs. Set `AICTE_PUBLIC_DISCOVERY=0` to exclude it and recreate the backend and worker. Scheduling requires `AUTO_DISCOVERY=1`. AICTE has not confirmed official support or ongoing access terms. Review the portal terms before use.

The adapter checks robots policy, uses an identifiable user agent, fetches the newest page and up to two rotating older pages of 12 cards with two seconds between each request, and stops on unexpected responses or any non-200 status (including 429). No retries, login, session reuse, redirects, private endpoints, arbitrary URL fetch or full-detail crawling. A partial scan is reported as degraded with a coverage note. It is a recent-listings sample, not a complete backfill or guaranteed recall of all CS internships. Pagination and coverage can change upstream. The worker stores the next page in the completed discovery task report. It wraps at the last page and keeps its position on request failure. Page boundaries shift as listings change, so some listings may be missed.

The existing CS-role/India/work-mode and stipend filters, deduplication, resume matching and alert pipeline are reused. Explicit government categories are classified separately; mixed eligibility labels remain reviewable and are preserved as evidence. A date-only deadline is interpreted as the end of that date in IST. No claims of paid stipend or eligibility are made from unknown fields. Source cards and detail links remain subject to verification by the applicant.

The optional authenticated Gmail label route remains available for recognizable AICTE posting alerts. Actual alert availability/format is unverified. The owner authorized a technical access request to the AICTE helpdesk; a response is pending. Do not claim unrestricted direct coverage or publish a release advertising supported AICTE access before policy and scheduled live verification are complete. A bounded, isolated live discovery run on 29 December returned 36 cards and kept 14 India-based CS matches. No applications or notifications were sent.
