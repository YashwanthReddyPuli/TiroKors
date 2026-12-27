# TiroKors
Open-source, self-hosted AI/data internship command center for India. Discover, match, prepare, approve and track — with the human in control.

The integration branch includes owner login, a discovery inbox, manual import, saved preferences and a PostgreSQL worker. AI matching, documents, application submission, communications and MCP remain separate work.

After signing in, use manual import or run discovery. Only enabled, verified boards in the source catalog are queried. Check Sources for failures and counts. A completed search may have zero matching internships. Set AUTO_DISCOVERY=1 to enable a search on initial startup and repeats at the saved interval. Scheduling defaults to off.

## Local Docker setup
Prerequisites: Git, Docker with Compose v2. Copy `.env.example` to `.env` and set a unique long PostgreSQL password and matching URL-encoded DATABASE_URL. Never commit .env.
Set OWNER_TOKEN in .env to a random secret generated with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Login stays disabled without it. See docs/CONTRACTS.md for the API and session flow.
```sh
docker compose up --build
```
Open http://127.0.0.1:8080 (local only). API health is proxied at /api/v1/health. Database health and one-shot migrations gate backend start. Run `docker compose logs` for diagnosis and `docker compose down` to stop (preserves DB volume). No port exposed for DB. Do not expose foundation to public network.
## Development
See [agent instructions](AGENTS.md), [architecture](docs/architecture.md), [contracts](docs/CONTRACTS.md) and [72-hour sprint](docs/SPRINT.md). Agents work in isolated branches; no unattended application submission, fake results or unauthorized integration.
## License
MIT — see LICENSE.
