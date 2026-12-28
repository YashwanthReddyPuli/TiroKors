# What works locally

The [v1.0.0 release](../../CHANGELOG.md) builds on [the local integration](https://github.com/YashwanthReddyPuli/TiroKors/pull/54). See [the release review](https://github.com/YashwanthReddyPuli/TiroKors/pull/55) for test evidence. Local use requires Docker Desktop or Docker Engine and Compose.

| Area | Implemented | Limits |
| --- | --- | --- |
| Discovery | 126 enabled employer boards across Greenhouse, Lever, Ashby and SmartRecruiters. India and role screening, work modes, duplicate handling, risk flags and manual import. | Listings and availability change. Restricted sites use supported email alerts or manual import. No Telegram channel ingestion. |
| Matching | Local ranking across resume versions, ATS heuristic, missing skills, related evidence and optional model-assisted gap priorities. | Automatic matching uses local evidence. Providers require a configured model and explicit comparison. |
| Materials | PDF and DOCX downloads, cover letter and recruiter drafts. | Verify formatting and facts yourself. No autonomous sending or job submission. |
| Tracking | Approval bound to a draft, outcome history, interviews, reminders, analytics and exports. | Record employer-site submission and uncertain outcomes manually. |
| Communications | Read-only Gmail, labeled job imports, dashboard notices, Telegram and SMTP. | Real mail formats and account permissions vary. No delivery while the laptop is asleep. |
| Local operations | Password enrollment, one-time recovery codes, session management, migrations, health checks, backup and restore. | Windows PowerShell and Linux Compose run separately in CI. A personal Windows installation needs a local check. |

## Verify a local installation

1. Run the [startup check](../../WINDOWS.md#everyday-commands) and sign in. Confirm the worker check-in under Settings.
2. Run discovery once. Inspect the source report even if the results are empty.
3. Compare a resume on a listing, review a tailored download and save a draft. Approval and submission are unnecessary for this check.
4. Restart the stack and confirm that the listing and draft persist.
5. Verify a backup. Check [optional services](15-live-checks.md) individually only if you intend to use them.
