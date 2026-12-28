# Gmail review inbox

Gmail is optional. Leave its variables blank to use manual interview tracking.

1. Enable the Gmail API for your Google project. Create a web OAuth client with the exact redirect URI `http://127.0.0.1:8080/gmail-return`. If using testing mode, allow your own account.
2. Set `GMAIL_CLIENT_ID` and `GMAIL_CLIENT_SECRET` in the private local .env. For `GMAIL_ENCRYPTION_KEY`, generate a fresh value with `python -c "import base64,secrets;print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"`. Keep it private. Replacing it invalidates existing encrypted tokens.
3. Run `docker compose up -d --wait backend worker`. Open the dashboard via 127.0.0.1. Sign in, open Settings, choose **Connect Gmail** and review the read-only consent. Complete the flow in the same session. Restart the flow if the backend restarts.
4. Check **Recent updates** in Settings. The worker checks roughly every five minutes when idle. Initial sync is limited to 20 messages and polling is bounded. Verify suggestions in Gmail before manually updating applications. A missing suggestion does not rule out an interview.
5. Use **Disconnect Gmail** before changing accounts. If revocation fails, check third-party access in your Google account.

The database retains encrypted OAuth tokens, a sync cursor and compact notices. The worker processes mail for classification without storing raw bodies. There is no Gmail sending tool. Live account validation is pending.

## Automatic job alerts

Create the exact Gmail label `TiroKors/Jobs`. Apply a Gmail filter for future job alerts, connect Gmail, enable **Import new job alerts** in Settings and save. Use the parent label itself. Older emails are excluded. The separate job cursor advances with the database transaction, independently of interview suggestions.

Supported direct link patterns cover LinkedIn, Indeed, Naukri, Internshala, Wellfound, Cutshort, Foundit, Hirist and Unstop. Sender authentication and matching link domains are required. Tracking redirects, attachments and ambiguous locations are skipped. Platform email templates vary. These parsers are tested with synthetic messages, and support for a URL pattern does not establish that a platform sends compatible email.

Plain text cards use separate lines for title, employer, location, optional work mode, skills, stipend and the direct HTTPS listing URL. A linked title can start an HTML card. A card without enough recognized skills can appear in Discover without a score. No job link is fetched or submitted.
