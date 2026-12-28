# TiroKors on Azure for Students

This optional template describes a single Ubuntu 24.04 x64 VM, a persistent Standard SSD OS disk, a static Standard public IP, a VNet, a NIC and a security group. It permits inbound SSH only from one IPv4 address. App and database ports remain private. Provisioning is separate from CI. The template never installs software, receives owner credentials or connects to a personal account.

## Before any spending

1. Check the student offer, subscription spending limit, region quota, VM availability and monthly free service meters in the Azure portal. Set cost alerts and keep the spending limit enabled. Alerts alone do not cap costs.
2. Estimate compute for a full month plus disk, public IP, outbound data and independent backup storage. A free compute allowance does not guarantee a free deployment. A deallocated VM can still incur disk and address costs.
3. The template requires an explicit size. The small B2ats_v2 option has limited RAM. Check memory during a build and a full discovery pass before relying on it. A larger VM can draw down student credit. The ARM build is separately tested, but this template deliberately pairs x64 sizes with the x64 image.
4. Choose a new, dedicated resource group. Confirm that the SSH client has a stable public IPv4 and keep the private SSH key on the client. If the address changes, update the trusted address from Azure before reconnecting. Do not open SSH to the world.

## Preview from Bash with Azure CLI

Use your own existing, empty resource group. Set VM_ADMIN to a non-root Linux username such as tkadmin. Sign in and select the correct subscription first. Review the proposed resources and costs before separately approving any deployment.

```bash
az account show --query '{subscription:name, state:state}'
az deployment group what-if --resource-group "$GROUP" \
  --template-file ops/azure/main.bicep \
  --parameters clientIPv4="$CLIENT_IPV4" vmSize="$SIZE" admin="$VM_ADMIN" sshPublicKey="$(cat "$HOME/.ssh/id_ed25519.pub")"
```

After approval the same parameters apply to `az deployment group create`. Connect as the chosen VM administrator. Install Docker Engine with the Compose plugin, Git, OpenSSL, Python 3, curl, age and util-linux. Allow the trusted VM administrator to run Docker. Docker access grants root-equivalent privileges. Enable Docker at boot. Place the reviewed checkout at /opt/tirokors owned by that user and follow the [private installation guide](../../docs/private-vm.md). Keep the default Compose project and database names. Use a single active worker. For the first run leave AUTO_DISCOVERY at 0 until preferences and backup recovery are verified. Keep the laptop worker stopped during cutover.

## Backups and monitoring

On a separate trusted device, generate the encryption identity with `age-keygen -o tk-backup.key` and derive the public recipient with `age-keygen -y tk-backup.key > recipients.txt`. Save the identity offline in two safe locations. Transfer only recipients.txt to the VM. Never put private keys or .env files in Git. From the checkout root on the VM run the following after confirming the app is healthy.

```bash
units="$(mktemp -d)"
bash ops/azure/render-units.sh "$(id -un)" "$units"
sudo install -d -m 700 -o "$(id -un)" /var/lib/tirokors-backups
sudo install -d -m 755 /etc/tirokors
sudo install -m 644 "$HOME/recipients.txt" /etc/tirokors/recipients.txt
sudo install -m 644 "$units"/tirokors-*.service "$units"/tirokors-*.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start tirokors-backup.service
sudo systemctl start tirokors-check.service
sudo systemctl enable --now tirokors-backup.timer tirokors-check.timer
systemctl list-timers 'tirokors-*'
```

The daily 02:30 IST timer verifies a database dump, encrypts it with age and publishes a completed archive atomically. Temporary plaintext exists inside a private directory during backup. After an abrupt shutdown check for abandoned .pending directories before restarting the service. Successful runs remove matching archives aged at least 14 days. Copy encrypted archives off the VM regularly. A VM-local backup alone cannot survive disk loss. The dump excludes live sessions, worker heartbeat and Gmail connections. Protect the separate .env and reconnect Gmail after recovery.

The five-minute local check requires a ready API, recent worker heartbeat, a nonempty encrypted archive newer than 26 hours and disk usage below 90 percent on the default filesystem. Inspect failures with `journalctl -u tirokors-check.service -u tirokors-backup.service`. This records health locally. An independent uptime monitor is needed to detect loss of the entire VM.

## Restore drill

Use a private recovery machine with a separate, empty Compose project. Keep its worker stopped. Never run the CI test-recovery script against a personal installation.

```bash
set -euo pipefail
umask 077
restore="$(mktemp -d)"
age -d -i "$HOME/tk-backup.key" "$ARCHIVE" | tar -xf - -C "$restore" manifest.json postgres.dump
python3 ops/recovery/verify_manifest.py "$restore/manifest.json"
docker compose -p tk-restore-test up -d --wait db
bash ops/recovery/restore.sh "$restore" tk-restore-test .env
```

Check the restored table counts and migration version. Securely remove the temporary plaintext and disposable database when finished. Do not point the personal worker at this drill. When retiring a VM, review the detached disk, public IP and remaining resources before deleting anything.
