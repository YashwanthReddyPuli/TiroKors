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

## TK-02 integration
Set OWNER_TOKEN to a randomly generated secret in the local .env (32+ bytes). No default. Use POST /api/v1/auth/login with Authorization: Bearer <token> from an owner-entered field. Clear the field immediately. Never persist it in browser storage. A successful login sets a revocable 12-hour HttpOnly SameSite=Strict cookie. GET /api/v1/auth/session checks login. POST /api/v1/auth/logout revokes the session. Send X-TiroKors: 1 on all authenticated writes including logout. Use same-origin requests. Local loopback only.

GET/PATCH /api/v1/preferences returns the full Preferences schema. Partial nested notification updates preserve siblings. GET /api/v1/tasks/{uuid} excludes job payloads. When registering discovery, use dependencies=[Depends(require_owner)] from app.core.owner on its router. Inject read_preferences().model_dump() into discovery. Use app.core.queue in short get_session_factory().begin() transactions. Enqueue with a stable idempotency key, claim matching kinds, then commit before processing. Pass the original task ID and attempt number to transition. Heartbeat before five minutes. On lost lease, stop. Retry only idempotent operations. No external side effects on automatic retries. TK-05 registers the discovery handler. POST /api/v1/discovery/runs returns 202 with task_id and reuses any active search. Poll GET /api/v1/tasks/{task_id} until completed or failed. Completed discovery tasks include summary. GET /api/v1/sources returns the latest completed report. AUTO_DISCOVERY=1 enables scheduled runs. Roles, excluded keywords and the INR floor affect new searches. Additional matching preferences remain stored for future use.

## TK-06

Owner-protected routes under /api/v1 use existing session and write headers. POST /resumes accepts multipart field file. GET /resumes lists id, name, created_at and recognized skills only. DELETE /resumes/{uuid} removes the snapshot and associated tasks. POST /opportunities/{uuid}/match accepts {"resume_id":"<uuid>","ai":false} and returns 202 with task_id. Poll GET /tasks/{task_id} for summary with score, ats, matched, missing, priority, ai and optional readability flags. Scores can be null. When ai is true, also supply provider matching the current settings or receive 409. AI only prioritizes gaps and must never add skills or change scores.

## TK-08 manual applications

All routes are owner-only under /api/v1. GET /applications returns the board. POST /applications accepts opportunity_id, resume_id, destination and optional cover_letter. Send the current revision when replacing a prepared, approved or failed draft. An opportunity has one record. POST /applications/{id}/approve requires revision and payload_hash from draftPayload.payloadHash. POST /applications/{id}/confirm requires those fields from the approved revision plus outcome (applied, needs_review or failed) and optional note. No action transmits a packet. Confirmation consumes approval.

PATCH /applications/{id} requires revision with optional status from transitions, note, interview_at and follow_up_at. Times require UTC offsets. Use null to clear dates. Resolving needs_review requires a note. GET /applications/{id}/history returns newest events first. GET /analytics returns total, by_status and ID lists due and upcoming. A 409 requires refreshing or resolving the conflict. Do not replay writes automatically.

The production workflow uses PostgreSQL rows and the readiness evaluator from the standalone approval module. The module's in-memory service is not the persistence layer. Question population and tailored document generation are not wired into this UI.
The analytics summary includes source, role and resume breakdowns with submission counts derived from history. A withdrawal before submission is excluded. A direct offer does not imply an interview.
