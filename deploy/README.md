# Deploy runbook (Ubuntu VPS)

## Architecture

```
Internet ──80/443──► Caddy (auto HTTPS) ──► admin.<base>  → admin nginx → api / chat (agent)
                                        ├─► shop.<base>   → site nginx  → api (public routes only)
                                        └─► status.<base> → Uptime Kuma
                      db, api, chat, bot: internal docker network only, no published ports
```

`<base>` is `<server-ip-with-dashes>.sslip.io` (free wildcard DNS: `203-0-113-10.sslip.io` resolves to `203.0.113.10`).

## 1. Create the server

Ubuntu 24.04, 2 GB RAM, **add your SSH public key in the provider's form** (it lands in `/root/.ssh/authorized_keys`).

## 2. One-time bootstrap (as root, once)

```bash
ssh root@<ip>
curl -fsSL https://raw.githubusercontent.com/vitaliitsymbalkb2025-code/CVrepo/main/deploy/server-setup.sh -o setup.sh
less setup.sh                      # read what you are about to run as root
EXTRA_PUBKEY="<contents of gha_deploy.pub>" bash setup.sh
```

It creates user `deploy`, copies the SSH keys, **turns off password and root login**, enables `ufw` (22/80/443),
`fail2ban`, automatic security updates, a swap file, Docker, clones the repo to `/opt/cvapp`, generates `.env`
with random secrets, and installs the daily backup cron (03:15, 14 days kept, in `/var/backups/cvapp`).
Test `ssh deploy@<ip>` in a second terminal before closing the root session.

## 3. First start

```bash
ssh deploy@<ip>
nano /opt/cvapp/.env            # LLM_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_ALLOWED_IDS
/opt/cvapp/deploy/deploy.sh
```

Then open `https://status.<base>` and **create the Uptime Kuma admin account immediately** (first visitor becomes
admin), and add monitors for `https://shop.<base>/` and `https://admin.<base>/api/health`.

## 4. Auto-deploy (GitHub Actions)

Repository → Settings → Secrets and variables → Actions:

| Name | Kind | Value |
|---|---|---|
| `DEPLOY_HOST` | secret | server IP |
| `DEPLOY_SSH_KEY` | secret | the **private** `gha_deploy` key (dedicated key, used for nothing else) |
| `DEPLOY_KNOWN_HOSTS` | secret | output of `ssh-keyscan -t ed25519 <ip>` (pins the server host key) |
| `DEPLOY_ENABLED` | variable | `true` |

Each push to `main` runs all tests and builds; only if they are green does the `deploy` job SSH in and run `deploy.sh`.

## Operations

```bash
docker compose -f docker-compose.prod.yml logs -f --tail 100 api   # logs
/opt/cvapp/deploy/backup.sh                                         # backup now
/opt/cvapp/deploy/restore.sh /var/backups/cvapp/db-<date>.sql.gz    # restore (asks for confirmation)
sudo fail2ban-client status sshd                                    # banned IPs
sudo ufw status verbose
```

## Security notes

- SSH: keys only, no root, `AllowUsers deploy`, `MaxAuthTries 3`, ufw rate-limits port 22, fail2ban bans brute force.
- Docker publishes ports itself and bypasses ufw, so the compose file publishes **only** Caddy's 80/443.
- Secrets live only in `/opt/cvapp/.env` (mode 600, untracked); GitHub holds just the deploy key.
- The CI deploy key can run docker (= root-equivalent) on one server; it is a dedicated key, rotate it if leaked.
- Backups are on the same server: good against mistakes, not against losing the server. Next step: copy them
  off-site (rclone to cloud storage).
