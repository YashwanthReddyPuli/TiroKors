# Notification & Reminder Adapters (`backend/app/communications/notifications`)

Stacked on `feat/communications` (PR #18).

## Configuration Requirements
All external transports default to `enabled=False`:
- **Telegram:** `TELEGRAM_BOT_TOKEN` (`SecretStr`), `TELEGRAM_CHAT_ID`
- **SMTP Email (owner alerts only, never recruiter outreach):** `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` (`SecretStr`), `OWNER_EMAIL`. The worker uses the SMTP username as sender and supports implicit TLS (465) or required STARTTLS (587).
- **In-App:** Enabled by default (`InAppNotificationAdapter`).

## Codex Scheduler & Database Integration
- Persist `NotificationSuitePreferences` (per-channel `enabled`, `quiet_hours_start_hour` / `quiet_hours_end_hour` in `Asia/Kolkata`, `reminder_interval_hours`, `enabled_events`) inside `Preference.settings`.
- Persist `(channel, idempotency_key)` delivery receipts in PostgreSQL so deduplication survives worker restarts.
- Enqueue `build_daily_digest(...)` in Codex's PostgreSQL task queue at `digest_hour_ist`.
