# AICTE access investigation · 2026-12-29

## Observed

- GET https://internship.aicte-india.org/robots.txt returned HTTP 200, with Allow: / for all user agents and a sitemap URL.
- GET https://internship.aicte-india.org/sitemap.xml returned a sitemap of site routes with a placeholder comment. It is not an established vacancy feed.
- GET https://internship.aicte-india.org/internships?q=AI returned a Next.js HTML application shell (184,625 bytes), rather than a parseable set of listing IDs. The public browse client invokes a search function at runtime. Some separate client assets could not be retrieved in the research environment. No private or undocumented endpoints were called.
- The public detail route supplied by the owner is a client-rendered page. Its indexed representation showed a loading placeholder. A direct GET of that detail URL returned 134,591 bytes with a loading placeholder and no eligibility text. The public recent URL returned 142,331 bytes and no posting IDs. Neither complete detail coverage nor an API contract was verified.
- [Terms](https://internship.aicte-india.org/terms-and-conditions) prohibit unauthorized access, interference and automated collection of other users' data. Public browsing and robots allowance alone do not establish a supported machine-readable interface or redistribution licence.
- No account, login, challenge, form submission, or student data was accessed.

## Delivery and next milestone

Direct discovery stays disabled under the repository's documented-and-permitted connector rule. The optional, already-authorized Gmail label path recognizes DMARC-authenticated AICTE sender domains and both observed posting URL formats. Explicit labeled fields can populate partial academic criteria, a deadline and a host type; missing details remain unknown. There are no fabricated listings or claims of a live AICTE email format.

Request documentation for a public listings API or feed (including pagination, stable IDs, eligibility fields, redistribution terms and rate limits) from internship@aicte-india.org. If AICTE confirms permitted public HTML retrieval instead, validate a bounded read-only public-page connector against actual rendered listings. Once a supported route is established, add timeout, pagination, deduplication, schema drift, 429 and blocked-access contract tests before enabling it, followed by a small live read-only check. Do not publish a release claiming direct AICTE coverage before that succeeds.
