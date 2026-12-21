# Deploy runbook (Ubuntu VPS)

## Architecture

```
Internet ──80/443──► Caddy (auto HTTPS) ──► admin.<base>  → admin nginx → api / chat (agent)
                                        ├─► shop.<base>   → site nginx  → api (public routes only)
                                        └─► status.<base> → Uptime Kuma
                      db, api, chat, bot: internal docker network only, no published ports
```

`<base>` is `<server-ip-with-dashes>.sslip.io` (free wildcard DNS: `203-0-113-10.sslip.io` resolves to `203.0.113.10`).

## 1. Create the server (Oracle Cloud Always Free)

Shape `VM.Standard.A1.Flex` (Ampere, **arm64**), 2 OCPU / 12 GB RAM is plenty, image **Ubuntu 24.04**, paste your
SSH public key in the create form, assign a public IPv4. All images in this stack (postgres, caddy, nginx, node,
python, uptime-kuma) are multi-arch, so the same compose file runs on arm64 and x86_64.
Default login user is `ubuntu` (not root).

**Open ports in the cloud firewall** (a second firewall, in front of the VM): Console -> Networking -> Virtual cloud
networks -> your VCN -> the subnet's **Security List** -> Add Ingress Rules, twice:
source CIDR `0.0.0.0/0`, IP protocol TCP, destination port `80`; and the same for `443`. (22 is open by default.)
Without this the site is unreachable and Let's Encrypt cannot issue certificates.

## 2. One-time bootstrap (once, via sudo)

```bash
ssh ubuntu@<ip>
curl -fsSL https://raw.githubusercontent.com/vitaliitsymbalkb2025-code/CVrepo/main/deploy/server-setup.sh -o setup.sh
less setup.sh                      # read what you are about to run with sudo
sudo EXTRA_PUBKEY="<contents of gha_deploy.pub>" bash setup.sh
```

It creates user `deploy`, copies your SSH key, **turns off password and root login** (`AllowUsers deploy`), removes
Oracle's default iptables `REJECT` rules so that `ufw` (22/80/443) is the only host firewall, enables `fail2ban`,
automatic security updates, Docker, clones the repo to `/opt/cvapp`, generates `.env` with random secrets, and
installs the daily backup cron (03:15, 14 days kept, in `/var/backups/cvapp`).
Test `ssh deploy@<ip>` in a second terminal before closing the first session. If you ever lock yourself out, use the
Oracle console connection.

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

## Home-VM mode (what is actually running now)

Same stack on a VirtualBox VM on a PC with no public IP (`MODE=vm`):

- `server-setup.sh` with `MODE=vm` opens only SSH (22) in ufw and installs Tailscale. `.env` gets
  `COMPOSE_FILE=docker-compose.prod.yml:docker-compose.vm.yml`: Caddy is switched off, admin/site/kuma listen on localhost.
- `vm-expose.sh` publishes them with **Tailscale Funnel** (outbound tunnel, valid HTTPS certificate, nothing is
  forwarded on the router): site `:443`, admin `:8443`, Uptime Kuma `:10000`.
- Auto-deploy uses a **self-hosted runner** on the VM (`install-runner.sh`, label `cv-vm`) because GitHub cannot reach
  the VM over SSH: repository variable `DEPLOY_MODE=runner`. Fork PRs need maintainer approval, so outside code never
  runs on the VM.
- The site is reachable only while the PC and the VM are on. The same files move to any VPS unchanged (`MODE` unset).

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
- Two firewall layers: the Oracle Security List (cloud) and ufw (host). Docker publishes ports itself and bypasses ufw, so the compose file publishes **only** Caddy's 80/443.
- Secrets live only in `/opt/cvapp/.env` (mode 600, untracked); GitHub holds just the deploy key.
- The CI deploy key can run docker (= root-equivalent) on one server; it is a dedicated key, rotate it if leaked.
- Backups are on the same server: good against mistakes, not against losing the server. Next step: copy them
  off-site (rclone to cloud storage).
