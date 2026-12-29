# Local HTTP API

The dashboard uses same-origin requests under `/api/v1`. The internal FastAPI port is private. The API is session-protected. For the complete request and response schemas run this from a running checkout.

```sh
docker compose exec -T backend python -c "import json; from app.main import app; print(json.dumps(app.openapi(), indent=2))"
```

| Endpoint | Purpose |
| --- | --- |
| GET /health and /ready | Liveness and database connectivity |
| GET /auth/session | Setup state and whether this browser is signed in |
| GET /opportunities | Filter and page through local listings |
| POST /opportunities/import | Save supplied listing fields without downloading arbitrary URLs |
| PATCH /opportunities/{opportunity_id}/lifecycle | Save, dismiss or restore a listing |
| GET /opportunities/{opportunity_id}/resume-ranking | Compare saved resume versions |
| GET /auth/sessions | List active sessions |
| DELETE /auth/sessions/{session_id} | Revoke a session |
| POST /auth/password/change and /auth/sessions/revoke-all | Require the current password |
| POST /auth/recovery/regenerate and /auth/recovery/redeem | Replace codes after reauthentication or redeem one code to reset a password |

Authentication errors omit submitted credentials. Use the dashboard for enrollment and keep the session cookie private.

## Data conventions
UTC timestamps internally, Asia/Kolkata display; currency INR by default, stipend period explicit; unknown != unpaid. Source/external ID unique, canonical dedupe across sources, preserve provenance. Use immutable resume/document versions and audit events. Database migrations owned by backend lead.

## Sessions, preferences and queue
Use same-origin requests under /api/v1/auth with X-TiroKors: 1 on writes. GET /session returns public setup and login status. POST /setup with the setup secret and password, save the recovery codes privately and POST /setup/acknowledge to start the first session. POST /login takes a password and optional remember_device. POST /logout revokes the current HttpOnly SameSite=Strict cookie. Protected APIs return 401 to anonymous clients. Keep the service on loopback.

GET/PATCH /api/v1/preferences returns the full Preferences schema. Partial nested notification updates preserve siblings. GET /api/v1/tasks/{uuid} excludes job payloads. When registering discovery, use dependencies=[Depends(require_owner)] from app.core.owner on its router. Inject read_preferences().model_dump() into discovery. Use app.core.queue in short get_session_factory().begin() transactions. Enqueue with a stable idempotency key, claim matching kinds, then commit before processing. Pass the original task ID and attempt number to transition. Heartbeat before five minutes. On lost lease, stop. Retry only idempotent operations. No external side effects on automatic retries. TK-05 registers the discovery handler. POST /api/v1/discovery/runs returns 202 with task_id and reuses any active search. Poll GET /api/v1/tasks/{task_id} until completed or failed. Completed discovery tasks include summary. GET /api/v1/sources returns the latest completed report. AUTO_DISCOVERY=1 enables scheduled runs. See the [screening policy](guides/03-discovery.md). Summary rejection_counts reports why postings were skipped.

## Resumes and matching

Owner-protected routes under /api/v1 use existing session and write headers. POST /resumes accepts multipart field file. GET /resumes lists id, name, created_at and recognized skills only. DELETE /resumes/{uuid} removes the snapshot and associated tasks. POST /opportunities/{uuid}/match accepts {"resume_id":"<uuid>","ai":false} and returns 202 with task_id. Poll GET /tasks/{task_id} for summary with score, ats, matched, missing, priority, ai and optional readability flags. Scores can be null. When ai is true, also supply provider matching the current settings or receive 409. AI only prioritizes gaps and must never add skills or change scores.

## Manual applications

All routes are owner-only under /api/v1. GET /applications returns the board. POST /applications accepts opportunity_id, resume_id, destination and optional cover_letter. Send the current revision when replacing a prepared, approved or failed draft. An opportunity has one record. POST /applications/{id}/approve requires revision and payload_hash from draftPayload.payloadHash. POST /applications/{id}/confirm requires those fields from the approved revision plus outcome (applied, needs_review or failed) and optional note. No action transmits a packet. Confirmation consumes approval.

PATCH /applications/{id} requires revision with optional status from transitions, note, interview_at and follow_up_at. Times require UTC offsets. Use null to clear dates. Resolving needs_review requires a note. GET /applications/{id}/history returns newest events first. GET /analytics returns total, by_status and ID lists due and upcoming. A 409 requires refreshing or resolving the conflict. Do not replay writes automatically.

The production workflow uses PostgreSQL rows and the readiness evaluator from the standalone approval module. The module's in-memory service is not the persistence layer. Question population remains separate. Tailored downloads are independent of the approved resume snapshot.
The analytics summary includes source, role and resume breakdowns with submission counts derived from history. A withdrawal before submission is excluded. A direct offer does not imply an interview.

## Documents, analytics and communication

Existing owner session and write-header rules apply under /api/v1.

- GET /opportunities/{oid}/materials/{rid} returns a local preview with text, diff, quality, cover and recruiter drafts. Add ?format=pdf or ?format=docx for a download.
- GET /analytics accepts ?format=csv or ?format=json for exports. The default is the tracker summary.
- GET /notifications returns configured, connected and items. Each notice includes message, at and per-channel delivery state.
- POST /gmail/connect returns a consent URL. POST /gmail/finish receives state and code bound to the initiating session. POST /gmail/disconnect requests revocation. Read-only Gmail signals never mutate applications.

## Discovery role and mode filters

GET /api/v1/discovery/role-presets returns presets and groups as maps of labels to role names. PATCH /api/v1/preferences accepts roles as a list of individual names or custom title phrases. Supply work_modes as a list of remote, hybrid and onsite. The UI maps online to remote. Selecting all three includes unspecified modes. A subset requires an explicit matching mode. GET /api/v1/opportunities accepts one role name or group:<family> and an optional work_mode including unknown. URL-encode punctuation such as +, # and &. Existing imports remain searchable without re-importing.

## Listing review and resume comparison

GET /api/v1/opportunities defaults to sort=match, with newest first for ties and unscored rows last. Other choices include newest, company, title, deadline, stipend (monthly INR) and preferred. A positive min_score (0–100) excludes lower and unscored matches. hide_applied=true omits confirmed submissions. The dashboard reads match_sort, match_minimum, hide_applied and select_best_resume from preferences. These defaults leave all scores visible, show submitted listings and preselect the best resume.

GET /api/v1/opportunities accepts sort=preferred. The preferred_skills field then contains the owner's matching terms. Listings include review_warnings. Application records expose reviewWarnings from the exact draft. Changing warning evidence that alters the warnings invalidates approval of the old draft.

GET /api/v1/opportunities/{id}/resume-ranking returns local per-version score, ATS estimate, matched and missing terms, flags, ID and filename. The endpoint requires an owner session. Migration 0010 adds shortlist.reports. Active and saved opportunities with recognized skills retain the ordered local reports in PostgreSQL. The list exposes only the winning summary and an opaque revision. Imports, resume changes and the periodic worker refresh the cache. Existing installations backfill on the next worker pass. The endpoint does not disclose resume text or call external models. Preparing from the preview reuses the existing PDF download and resume upload endpoints. Saving and approving remain separate actions.

Migration 0007 adds one transient worker_status record, excluded from backups. Owner-only GET /api/v1/notifications adds worker.state (waiting, recent, stale), checked_at when available, and only for recent check-ins, boolean auto_discovery, email, telegram and providers (gemini, groq, openai). No secrets, destinations or connectivity probes. Clients must not treat configuration presence as successful delivery.

### Shortlist and alert preferences

Migration 0008 adds a separate Gmail job cursor, an opt-in timestamp and a local shortlist cache. New settings include gmail_jobs and notifications.match_alerts (both false by default) and notifications.threshold (1–100, default 85). An opportunity may include best_match with resume_id, score and missing. Eligible listings with two or more recognized skills use the same ranking order as manual comparison. Highest coverage wins, then fewer required gaps, related project and skill evidence, newest upload and descending ID. Match results may include required_gaps, inferred from explicit requirement phrases and sections. Optional or alternative qualifications are skipped by this heuristic. AI requests remain opt-in and may include required_missing, a subset of recognized missing skill names. Raw listing and resume text stay local.

The job importer only reads new supported cards under TiroKors/Jobs. Expired page tokens restart the same fixed time window. Deleted messages are skipped. Other HTTP failures leave the job checkpoint unchanged. Job imports never advance the interview cursor.

In preferences, notifications.digest_hour, quiet_start and quiet_end accept integer IST hours from 0 through 23. Defaults are 9, 22 and 7 respectively. The interval includes the start and excludes the end. Equal hours disable quiet time. A daily digest scheduled during quiet time moves to the first hour after it ends. Private match alerts bypass the digest schedule and respect quiet time.

The optional embedding_model preference is blank by default. POST /opportunities/{id}/match can explicitly supply the configured embedding_model name. Stale selections return HTTP 409. Only an explicit request can trigger a call to the fixed Ollama embedding endpoint. The optional semantic result contains status and up to three links between recognized skill names. Local related evidence breaks ties after coverage and required gaps, before upload recency. Neither local relationships nor embeddings convert missing terms into exact matches.

Academic discovery extends Preferences with optional `academic_profile` (partial nested patches preserve siblings). Opportunities include `academic_requirements`, computed `academic_status`, `academic_reasons`, and `host_type`. The opportunity list accepts `academic_status`, `host_type`, and `sort=urgent`. These fields live in existing JSON storage; no new migration is required. Geographic eligibility retains its existing meaning. Unknown academic or host data remains unknown/reviewable. Direct AICTE discovery is experimental and disabled by default; the explicit operator permission flag enables a bounded recent-listing scan while the policy status remains unverified.
