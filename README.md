# TiroKors
Open-source, self-hosted CS and quant internship dashboard for India. Discover, match, prepare, approve and track — with the human in control.

Use the **feat/discovery-review** branch for the [draft integration](docs/INTEGRATION.md). It includes the discovery dashboard, resume comparison, tailored downloads, application review, interview tracking, analytics exports, optional alerts and a local read-only MCP server. This branch is under review. Submission stays manual.

New profiles search 62 CS categories. Existing profiles can select **Settings → CS only → Save preferences**. All 72 categories remain available for customization. [Choose roles and work modes](docs/guides/03-discovery.md).

After signing in, use manual import or run discovery. Only enabled, verified boards in the source catalog are queried. Check Sources for failures and counts. A completed search may have zero matching internships. Set AUTO_DISCOVERY=1 to enable a search on initial startup and repeats at the saved interval. Scheduling defaults to off.

[Optional AI, Gmail, Telegram and email checks](docs/guides/15-live-checks.md)

## Local Docker setup
Prerequisites: Git, Docker with Compose v2. Copy `.env.example` to `.env` and set a unique long PostgreSQL password and matching URL-encoded DATABASE_URL. Never commit .env.
Set OWNER_TOKEN in .env to a random secret generated with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Login stays disabled without it. See docs/CONTRACTS.md for the API and session flow.
```sh
docker compose up --build --wait
```
Open http://127.0.0.1:8080 (local only). API health is proxied at /api/v1/health. Database health and one-shot migrations gate backend start. Run `docker compose logs` for diagnosis and `docker compose down` to stop (preserves DB volume). No port exposed for DB. Do not expose foundation to public network.
## Development
See [agent instructions](AGENTS.md), [architecture](docs/architecture.md), [contracts](docs/CONTRACTS.md) and [72-hour sprint](docs/SPRINT.md). Agents work in isolated branches; no unattended application submission, fake results or unauthorized integration.
## License
MIT — see LICENSE.

## Resume matching

Open Resumes to upload a readable PDF or DOCX (up to 10 MB). Each distinct file creates a snapshot. PostgreSQL stores extracted text, filename and digest without the original binary. Protect your database volume and backups. Remove deletes a snapshot and its match jobs from the active database.

Select a listing in Discover, pick a resume and compare. Skill coverage counts recognized terms in the listing title and description found in the resume. The separate ATS estimate weights keyword coverage at 80 points and basic readability at up to 20. Neither estimates acceptance. No recognized skills means no score.

Optional gap ranking requires a provider and model ID under Settings. Set the matching worker secret in .env (GEMINI_API_KEY, GROQ_API_KEY or OPENAI_API_KEY) and recreate the worker. Ollama uses host.docker.internal on port 11434 and requires a reachable local model. Keep the host service private. Each comparison defaults to local scoring. Opting in sends the selected model ID and recognized matched and missing skill names to the chosen endpoint. Provider errors leave the local score intact.

## Application tracker

Open a listing in Discover, choose Prepare application and select a resume. Verify the HTTPS destination and add an optional cover letter. In Applications, review and approve the exact packet. Editing the draft cancels its approval. Submit manually on the official site and record the outcome separately. TiroKors does not transmit the packet. An uncertain outcome needs a verification note before resolution.

Use the board or list to track interviews, offers and follow-ups. Enter times in IST. Due reminders appear on the board. Configure optional [owner alerts](docs/guides/08-notifications.md) under Settings. Removing a resume deletes its extracted text and match jobs. An existing application retains its cover letter, destination, filename, version ID, digest and event history.
