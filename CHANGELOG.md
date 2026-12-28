# Changelog

## 1.0.0 · 2026-12-28

First stable release of TiroKors for a single owner running Docker locally.

### Daily workflow

- Search verified employer feeds for internships open to applicants in India. Filter by role, location, work mode and stipend. Review source failures and import additional listings manually.
- Compare resume versions, inspect skill coverage and required gaps, and review tailored PDF or DOCX downloads. Optional AI calls prioritize recognized skill gaps.
- Prepare an application, approve a specific draft and record the outcome after submitting manually. Track interviews and follow-ups and export analytics.
- Optionally import supported Gmail job alerts, review interview suggestions and receive owner-only Telegram or email updates.

### Local operation

- One-time password enrollment, eight recovery codes and revocable sessions replace routine token login.
- Resume interrupted enrollment with the original setup secret and password. Confirmation accepts Unicode passphrases.
- Check service health, back up the correct Compose project and detect a missing configuration in a known Windows installation.
- Private dashboard on loopback. Scheduled discovery and external integrations are off by default.

### Upgrade from the earlier preview

Back up the original project and keep the matching private environment file. Migration 0008 adds shortlist and email checkpoints. Migration 0009 adds password setup and sessions. Keep the original signing key and use the existing owner token once during enrollment. See [the upgrade checklist](WINDOWS.md#update-an-existing-installation). To roll back, use the earlier checkout and a separate restore of its matching pre-upgrade backup.

### Known limitations

- A sleeping laptop pauses background jobs. Source availability, email formats and provider quotas vary.
- Document extraction requires readable text and can lose layout. Review claims and formatting before using any draft.
- Current tests use disposable accounts and synthetic data except for public board reads. The owner confirmed local verification. Check each optional integration with your own account before relying on alerts.
