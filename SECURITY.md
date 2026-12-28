# Security

TiroKors is a single-owner application intended for a trusted computer. Keep the dashboard bound to 127.0.0.1. Anyone with administrative access to the Docker host can access data and perform account recovery.

## Report a vulnerability

Use GitHub's private vulnerability reporting option under Security if available. Otherwise contact the maintainer privately before sharing technical details. Include the affected commit, impact and a minimal reproduction using synthetic data. Never post credentials, recovery codes, OAuth callbacks, resumes, mailbox contents, database dumps or unredacted logs in a public issue.

## Protect your workspace

- Keep the checkout and backups out of shared folders. Local dumps contain personal data and password hashes. Store them on encrypted storage and keep the matching environment file separately.
- If credentials leak, revoke affected provider tokens, change your password, regenerate recovery codes and revoke other sessions. Review [recovery instructions](docs/guides/02-first-run.md) before changing signing keys.
- Review [data handling](docs/guides/12-privacy.md) before enabling external services. Verify employers and destinations independently. Treat imported job descriptions and email as untrusted input.

## Checks

CI scans the checkout for secrets and audits Python and frontend dependencies. Automated checks are limited to the versions, files and advisories available at test time.
