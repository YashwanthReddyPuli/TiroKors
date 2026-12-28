# Run TiroKors on a private Linux VM

The worker, web server and database share one host. Closing your laptop disconnects the dashboard and leaves scheduled discovery running. This setup uses SSH forwarding and the existing loopback login and Gmail callback. It needs no public web endpoint.

## Before starting

Use a Linux VM with a persistent disk, Docker Engine, Compose v2 or newer, OpenSSL, Python 3 and Git. On a free tier check the VM, storage, public address, network and backup allowances in the console before provisioning. A stopped or reclaimed VM cannot send alerts. Keep encrypted backups off the VM.

Use key-based SSH and restrict incoming traffic to SSH from trusted addresses. Keep 8080, 8000 and 5432 closed. Keep the Compose port mapping bound to 127.0.0.1. Enable Docker at boot. Use a private administrator account.

## Fresh installation

Check out the commit you reviewed in a fresh clone. From its root run the following once. This creates a new empty database installation. To preserve existing applications and resumes, follow the repository recovery procedure on a separate target first. Avoid running two workers against the same inbox or sending duplicate alerts.

```bash
set -eu
umask 077
test ! -e .env
password=$(openssl rand -hex 32)
session=$(openssl rand -hex 32)
bootstrap=$(openssl rand -hex 32)
sed -e "s/REPLACE_WITH_UNIQUE_PASSWORD/$password/g" \
    -e "s/^SESSION_SECRET=.*/SESSION_SECRET=$session/" \
    -e "s/^BOOTSTRAP_SECRET=.*/BOOTSTRAP_SECRET=$bootstrap/" \
    -e 's/^AUTO_DISCOVERY=.*/AUTO_DISCOVERY=0/' .env.example > .env
unset password session bootstrap
docker compose up -d --build --wait --wait-timeout 240
docker compose ps -a
curl -fsS http://127.0.0.1:8080/api/v1/ready
```

Store a separate secure copy of .env for recovery. Never post it in chat, screenshots or logs. Confirm the migration exited successfully and the database, backend, frontend and worker are running. After verifying preferences and backups, set AUTO_DISCOVERY=1 and rerun the Compose startup command to schedule discovery.

## Access from Windows

Stop any local service using port 8080 first. In PowerShell, substitute your SSH username and server address.

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8080:127.0.0.1:8080 user@server
```

Keep that session open while using [the dashboard](http://127.0.0.1:8080). Follow [first-time password setup](guides/02-first-run.md) using the server BOOTSTRAP_SECRET. Check the worker status in Settings. For Gmail use that exact address and register the callback http://127.0.0.1:8080/gmail-return in your OAuth client. The browser must be on the device running the tunnel. A server-side Ollama connection cannot use a laptop that is powered off. Local skill scoring needs no provider.

Configure integrations in the server .env as needed, then run `docker compose up -d --wait`. Enable the desired channels and quiet hours in Settings. Keep enrollment and application approvals manual. Close the SSH session when finished.

## Operations

Run `bash ops/recovery/backup.sh tirokors "$HOME/tirokors-backups" .env` from the repository root with the default project and database names. Protect backups as sensitive resume and application data. Copy an encrypted backup off the host and test recovery separately. Store secrets separately. Restoring a backup requires Gmail reconnection.

Before updating, back up the database and verify the new commit. Rebuild with the same Compose command as installation. Check readiness and worker status again. To pause all services use `docker compose stop`. Preserve the database volume.

See [Azure setup and encrypted recovery](../ops/azure/README.md) for optional infrastructure and systemd timers.
