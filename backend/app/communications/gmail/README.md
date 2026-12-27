# Read-Only Gmail Integration Adapters (`backend/app/communications/gmail`)

Stacked on `feat/communications` (PR #18).

## Google Cloud Setup & OAuth Requirements
- **API:** Enable **Gmail API** (`gmail.googleapis.com`) in Google Cloud Console.
- **Scope:** `https://www.googleapis.com/auth/gmail.readonly` ONLY (enforced by `GmailOAuthAdapter`; write/send/modify scopes are rejected).
- **Consent Screen:** Configure External (Testing mode with explicit owner test user) or Internal; PKCE (`S256`) + `state` CSRF validation enabled.
- **Credentials (env):** `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET` (optional for public PKCE), `GOOGLE_OAUTH_REDIRECT_URI`.

## Codex Integration Points
- Implement `CredentialStoreInterface` backed by encrypted DB/secret storage.
- Wire `GmailOAuthAdapter` and `GmailSyncAdapter` into Codex's owner-authenticated routes and background worker.
- Route `CorrelationOutcome(requires_manual_review=True)` to the owner review queue; never auto-apply or send emails from inbound email triggers.

## Verification Status
- **Tested (Mocked HTTP + Synthetic Fixtures):** OAuth PKCE/state/scope enforcement, refresh, revocation, incremental `historyId` sync, `404` expired cursor recovery, `429` retry, 9-category classification, correlation, and log redaction.
- **Pending (Requires Owner Google Cloud Project):** Live Google OAuth consent flow and real Gmail API sync.
