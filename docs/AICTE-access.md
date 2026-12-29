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

The adapter is implemented and contract-tested but **disabled by default**. After AICTE confirms permitted automated public catalogue access, an operator may set `AICTE_PUBLIC_DISCOVERY=1` in the local ignored `.env` and recreate the backend and worker. With `AUTO_DISCOVERY=1`, the worker includes it in its normal schedule. Source policy stays visibly unverified until a supported contract is established. Do not enable it while permission is unresolved.

The adapter checks robots policy, uses an identifiable user agent, fetches at most three newest pages of 12 cards with two seconds between each request, and stops on unexpected responses or any non-200 status (including 429). No retries, login, session reuse, redirects, private endpoints, arbitrary URL fetch or full-detail crawling. A partial scan is reported as degraded with a coverage note. It is a recent-listings sample, not a complete backfill or guaranteed recall of all CS internships. Pagination and coverage can change upstream. A larger historical sync or incremental indexing needs a separate approved access and quota design.

The existing CS-role/India/work-mode and stipend filters, deduplication, resume matching and alert pipeline are reused. Explicit government categories are classified separately; mixed eligibility labels remain reviewable and are preserved as evidence. A date-only deadline is interpreted as the end of that date in IST. No claims of paid stipend or eligibility are made from unknown fields. Source cards and detail links remain subject to verification by the applicant.

The optional authenticated Gmail label route remains available for recognizable AICTE posting alerts. Actual alert availability/format is unverified. The owner authorized a technical access request to the AICTE helpdesk; a response is pending. Do not claim unrestricted direct coverage or publish a release advertising supported AICTE access before policy and scheduled live verification are complete.
