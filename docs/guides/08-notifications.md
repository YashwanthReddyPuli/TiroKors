# Owner alerts

Check Settings → Notifications → Recent updates for local notices. External channels are optional and send update counts to the configured owner. They can generate real messages when enabled.

- For Telegram, set `TELEGRAM_BOT_TOKEN` and your private `TELEGRAM_CHAT_ID` in .env.
- For email, set `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` and `OWNER_EMAIL`. The default `SMTP_PORT=465` uses implicit TLS. To use mandatory STARTTLS, set `SMTP_PORT=587`. Authentication only proceeds after TLS succeeds. Other ports disable email delivery.
- Recreate the worker with `docker compose up -d --wait worker`. Enable only the desired channels in Settings and save.

Delivery checks run roughly every five minutes while idle. Quiet hours default to 22:00–07:00 IST. Equal start and end hours disable quiet time. The digest defaults to 09:00 IST and moves to the end of quiet time if necessary. The worker checks during that hour, once per channel per day, for notices from the previous 24 hours. A stopped worker may miss that window. Check the dashboard for delivery status. Unknown outcomes are never retried automatically. Live delivery is pending validation.

### Check the worker

Settings shows the last worker check-in, whether scheduled discovery is enabled, whether Telegram and email configuration is complete, and whether the selected cloud provider has a key. Ollama runs locally and requires a model name. These are configuration checks only. They cannot confirm whether a credential works, a model is installed or a message was delivered.

The worker checks in roughly once a minute between tasks. After ten minutes without an update, the dashboard hides stale configuration. Check `docker compose ps worker` and `docker compose logs --tail 40 worker` locally. After editing .env, recreate the worker. Do not share logs containing private information.

Enable Telegram and **Private match alerts** for detailed notifications to a positive private chat ID. Set a minimum coverage between 1 and 100 percent. New qualifying listings can trigger one alert each outside the digest, respecting quiet hours. Messages may include employer, role, location, stipend, deadline, short resume identifier and skill highlights. Dismissed, expired, already tracked and flagged opportunities are excluded. Unknown outcomes are reserved to prevent duplicate sends.
