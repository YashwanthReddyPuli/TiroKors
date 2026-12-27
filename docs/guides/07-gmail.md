# 07 — Gmail Integration Prerequisites (Standalone / Awaiting Integration)

> [!IMPORTANT]
> **Status:** Standalone & awaiting integration (TK-09, PR #18 & PR #30). Gmail OAuth sync is **not yet wired** into the running `feat/applications` dashboard.

## Planned Google Cloud Setup (When Integrated)
1. Create a project in **Google Cloud Console** and enable the **Gmail API**.
2. Configure the **OAuth Consent Screen** (External in *Testing* mode, adding only your own Gmail address as a test user).
3. Create an **OAuth 2.0 Client ID** (Web application) with redirect URI `http://127.0.0.1:8080/api/v1/auth/gmail/callback`.
4. **Minimum Scope Enforced:** `https://www.googleapis.com/auth/gmail.readonly` only. TiroKors never requests mailbox passwords or write/send/delete scopes.
5. Inbound emails are treated as untrusted data; ambiguous matches are routed to an owner review queue.
