# Integration contracts — v0
Lead owns changes to this document. Foundation endpoints GET /api/v1/health, /health (liveness), /ready and /api/v1/ready (DB availability), /api/v1/status; no real jobs until discovery implementation. Frontend accesses relative /api paths via nginx. Backend listens on internal 8000. Postgres on internal 5432. Health status must not imply full app functionality.

## Feature contract (proposed, implement later)
- GET /api/v1/opportunities: paginated data, source, status, filters, cursor. Listing: id, source_id, external_id, title, company, location, country, work_mode, description, apply_url, job_type, posted_at, first_seen_at, last_seen_at, stipend_min/max, currency, period, eligibility, evidence. Unknown values null.
- POST /api/v1/discovery/runs: 202 + task id; GET /api/v1/tasks/{id}: progress/error. POST /api/v1/opportunities/import: manual description/URL (do not fetch arbitrary URLs).
- GET/PATCH /api/v1/preferences; upload base resume via POST /api/v1/resumes; POST /api/v1/opportunities/{id}/match and /artifacts as asynchronous work.
- POST /api/v1/applications; POST /api/v1/applications/{id}/approve; confirm submission separately; PATCH status; GET /analytics.
- Every mutating or personal-data endpoint requires owner authentication. MCP read-only by default with scoped auth, no approval bypass. Errors use HTTP status plus structured details. DB owns canonical truth; retries deduplicate and uncertain external submission becomes NeedsReview.
## Data conventions
UTC timestamps internally, Asia/Kolkata display; currency INR by default, stipend period explicit; unknown != unpaid. Source/external ID unique, canonical dedupe across sources, preserve provenance. Use immutable resume/document versions and audit events. Database migrations owned by backend lead.
