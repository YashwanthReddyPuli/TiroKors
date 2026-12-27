# Communications Module (`backend/app/communications`)

Isolated implementation for TK-09: Gmail recruitment event classification, ambiguous-match review queue, follow-up reminders, scheduled digests, and deduplicated notification transports.

## Integration Wiring (for Codex / TK-02 & TK-08)
- **Gmail OAuth:** Use read-only scope `https://www.googleapis.com/auth/gmail.readonly` (never request mailbox passwords). Feed fetched `GmailMessage` objects and tracked `ApplicationRef` records into `CommunicationsService.process_gmail_events(...)`.
- **Ambiguity Review:** Any message with `requires_manual_review=True` is placed into `ReviewQueueItem` and must be confirmed by the owner before mutating application status.
- **Transports:** Implement `NotificationTransport` (`send(payload)`) for Telegram Bot API (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) and SMTP/email (`SMTP_HOST`, etc.), passing them to `CommunicationsService(transports=...)`.
- **Approval Gate:** Never send recruiter outreach emails without explicit one-time user approval.
