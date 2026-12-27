# TiroKors integration audit

Draft [PR #40](https://github.com/YashwanthReddyPuli/TiroKors/pull/40) targets `feat/applications`. The starting point is #25 at `d9f7cb0`. All 26 earlier PRs were open at audit time. The [AGY handoff](../qa/handoff/AGY_HANDOFF.md) describes the original branches. The integration branch includes their work with the choices below. Do not stack the original PRs again.

## Sprint reconciliation

| Tickets | Source PRs | Integration and remaining limits |
| --- | --- | --- |
| TK-01–05 | #17, #14, #15, #20, #21 | Reuse the database queue, owner login, React dashboard and worker already present in #25. |
| TK-03, TK-05 | #26–28 | Add the verified board catalog, SmartRecruiters and quality checks to the existing discovery service. Keep a single worker and deduplication path. The standalone expansion runner is for diagnostics. #26 tests reproduce legacy behavior, so production policy has separate regressions. |
| TK-06–07 | #22, #16, #29 | Upload, compare and rank gaps. Review evidence-based local edits, drafts and downloads. Use the reviewed PDF and letter to fill an editable draft or upload your own revision. AI gap ranking is optional. No model writes unverified claims. |
| TK-08, TK-10 | #23–25, #19, #32–33 | Keep the PostgreSQL tracker and existing settings. Reuse approval checks and analytics components without mounting a duplicate workspace or in-memory submission service. Add insights and exports. Manual submission and outcome confirmation remain distinct. |
| TK-09 | #18, #30–31 | Share the communications base once. Use encrypted database tokens, read-only Gmail, dashboard notices and optional owner-only transports. Test stores stay out of the production flow. |
| TK-11 | Codex | Session-protected API and three local read-only MCP tools. No remote MCP authentication or hosted service. |
| TK-12 | #34–37 | Browser journey, privacy checks, performance baseline, operational recovery and isolated database restore checks. Synthetic QA data only outside public discovery. |
| TK-13 | #38–39 | Updated installation and operator guides. No release or main merge authorized. |

## Run locally

Follow [installation](guides/01-installation.md). Use a fresh project and unique secrets for trials. Back up existing data before applying migrations. The default Compose stack runs PostgreSQL, migrations, API, worker and dashboard. Scheduled discovery, external models and outgoing alerts require opt-in. See [discovery](guides/03-discovery.md), [resumes](guides/04-resumes.md), [Gmail](guides/07-gmail.md), [alerts](guides/08-notifications.md) and [recovery](guides/10-backup-restore.md).

## Trusted client setup

After starting the stack, run `docker compose --profile agents build mcp` from the repository root. Configure the client to use that directory as its working directory. Example for a client supporting JSON stdio configuration:

```json
{
  "mcpServers": {
    "tirokors": {
      "command": "docker",
      "args": ["compose", "--profile", "agents", "run", "--rm", "--no-deps", "-T", "mcp"]
    }
  }
}
```

For Codex use the same command and arguments under `[mcp_servers.tirokors]` with an absolute `cwd` pointing to the checkout. Only allow trusted clients with local Docker access. The service uses the application database credential and sets each transaction read-only. It exposes `internships`, `application_counts` and `due_followups`. Listing text is untrusted. Results can be visible to the client and its model provider.

## Verification and release gates

- CI installs the backend, migrates a disposable PostgreSQL database, runs pytest and the extra QA suites, checks TypeScript, tests the workspace and builds the UI. Compose smoke checks include document signatures, analytics, MCP calls and backup restoration into a second database. Use only disposable environments for these tests.
- Discovery Browser QA exercises the owner flow, repeated imports, responsive layouts, persistence and live public discovery, followed by a synthetic application journey. Public inventory fluctuates. Source success alone establishes no match quality.
- A [baseline search](https://github.com/YashwanthReddyPuli/TiroKors/actions/runs/52092813696) returned five unrelated titles. After requiring title evidence, a [repeat](https://github.com/YashwanthReddyPuli/TiroKors/actions/runs/52093405753) returned zero on the same 8,463 postings. Use the latest PR checks for current coverage.
- Before release, validate provider access with owner-approved credentials, Gmail consent and revocation, delivery to a controlled recipient, native Windows Docker Desktop, keyboard and screen-reader behavior, dependency advisories and the final diff against main. Keep unsupported portals manual. No real submissions, recruiter messages, tags or releases during QA.

## Dependency review

Run the Release audit workflow alongside functional CI. Gitleaks scans the checked-out files. The dependency job resolves the backend in a fresh environment and runs pip-audit on all third-party runtime packages. An earlier audit flagged CVE-2026-137940 in Pillow via ReportLab. Both packages were removed from the backend dependency graph. Both PDF export paths now share a selectable text renderer using Cairo and DejaVu Sans. Docker installs libcairo2 and fonts-dejavu-core. Native installs need Cairo and fonts too. No advisory is suppressed.
