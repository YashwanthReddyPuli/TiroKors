# Owner alerts

Check Settings → Notifications → Recent updates for local notices. External channels are optional and send update counts to the configured owner. They can generate real messages when enabled.

- For Telegram, set `TELEGRAM_BOT_TOKEN` and your private `TELEGRAM_CHAT_ID` in .env.
- For email, set `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` and `OWNER_EMAIL`. Use a provider supporting implicit TLS on port 465.
- Recreate the worker with `docker compose up -d --wait worker`. Enable only the desired channels in Settings and save.

Delivery checks run roughly every five minutes while idle. Quiet hours run from 22:00 to 07:00 IST. Digest mode checks during the 09:00 hour, once per channel per day, for notices from the previous 24 hours. A stopped worker may miss that window. Check the dashboard for delivery status. Unknown outcomes are never retried automatically. Live delivery is pending validation.
