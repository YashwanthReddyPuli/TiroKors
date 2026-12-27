# 08 — Notifications & Reminders (Opt-In Defaults)

All external notification channels (**Telegram** and **SMTP Email**) default to **disabled** (`false`).

## Current Status
- **In-app / Preferences:** Saved in `Preferences` (`telegram: false`, `email: false`, `digest: true`).
- **Telegram Bot API & SMTP Adapters:** Standalone & awaiting scheduler integration (PR #18 & PR #31).

## Configuration Variables (When Integrated)
- **Telegram:** `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (owner alerts only; never contacts recruiters).
- **SMTP Email:** `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_TO` (owner alerts only).
- **Quiet Hours:** Configured in `Asia/Kolkata` (IST) so overnight alerts are suppressed.
