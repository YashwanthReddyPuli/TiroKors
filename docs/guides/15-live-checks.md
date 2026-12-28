# Optional live checks on Windows

Discovery, manual tracking and local resume scoring work without these accounts. Set up one integration at a time. Keep all values in the local, Git-ignored `.env`. Never share that file, screenshots of credentials, OAuth codes or tokens. Do not put private keys into chat or GitHub. If you use an agent, enter the secrets yourself in a private editor. Do not show the agent your screen while doing this.

## Choose one AI provider

Use [Google AI Studio](https://aistudio.google.com/apikey) for a Gemini key, or configure another [supported provider](05-ai-providers.md). For Gemini set `GEMINI_API_KEY` and choose an available model from your account. Local Ollama uses no cloud API key. A real cloud comparison can consume quota.

In Settings save the provider and model. Compare a synthetic resume mentioning Python against a synthetic posting requiring Python and SQL. Enable AI for that comparison. Look for a prioritized missing skill such as SQL. A local score alone does not confirm the remote model worked.

## Read interview invitations

Use a personal test mailbox if possible. Enable the Gmail API in [Google Cloud](https://console.cloud.google.com/), choose a web OAuth client and use `http://127.0.0.1:8080/gmail-return` exactly. Add the account as a test user if required. Put `GMAIL_CLIENT_ID` and `GMAIL_CLIENT_SECRET` in the local file. Generate `GMAIL_ENCRYPTION_KEY` locally following the [Gmail guide](07-gmail.md). Keep an existing key unchanged. The account owner must complete read-only consent from Settings. This permission covers mailbox reading, including mail unrelated to applications.

Check for a suggestion matching a known recent interview email in Recent updates. Initial sync covers at most 20 messages. Linking the account is separate from verifying classification.

## Receive owner alerts

For Telegram, use [BotFather](https://t.me/BotFather), create a dedicated bot with `/newbot`, then open the new bot and press Start. Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` for your private conversation. Confirm the chat belongs to you before enabling alerts. Avoid third-party token tools.

For the TK-18 Gmail SMTP setup use `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587` for STARTTLS, your full sender address as `SMTP_USER`, a [Google app password](https://myaccount.google.com/apppasswords) as `SMTP_PASSWORD` and your personal destination as `OWNER_EMAIL`. This requires an eligible account with two-step verification. Do not use your normal password. Receiving notices by email is independent of Gmail interview detection.

## Verify after installation

After changing the file on an installed stack, run `docker compose up -d --wait backend worker` from the repository. Allow time for Settings to refresh. Credential presence does not prove connectivity.

Only enable sending if you want a real notification to your own account. Enable one channel, turn digest off and save. Outside quiet hours, create a synthetic draft for review. Do not approve or submit it. Check Recent updates and the destination after the next delivery cycle. Check [alert timing](08-notifications.md) before investigating delays. Disable the channel again if this was just a test. Share only pass/fail and redacted errors.

### Find your Telegram chat ID locally

For a fresh dedicated bot, put only its token in `TELEGRAM_BOT_TOKEN` first and recreate the worker. Keep Telegram delivery disabled. In a private chat with your new bot, send `/start`. From PowerShell in the installed project, run this read-only lookup. It uses the token inside the worker and lists only private chat IDs for recent start commands. Never paste the token into a URL or share the output.

```powershell
@'
import os, httpx
try:
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    assert token
    result = httpx.get("https://api.telegram.org/bot" + token + "/getUpdates",
                       timeout=10, trust_env=False, follow_redirects=False)
    result.raise_for_status()
    chats = set()
    for update in result.json()["result"]:
        msg = update.get("message", {})
        chat = msg.get("chat", {})
        if chat.get("type") == "private" and msg.get("text") == "/start":
            chats.add(chat["id"])
    print("Private chat ID:", chats.pop()) if len(chats) == 1 else print("No unique private chat. Leave alerts disabled.")
except Exception:
    print("Lookup failed. Check bot configuration locally.")
'@ | docker compose exec -T worker python -
```

Only use a bot you created exclusively for yourself. If the ID is uncertain or you see multiple chats, leave delivery disabled. Set `TELEGRAM_CHAT_ID` locally and recreate the worker again before testing.
