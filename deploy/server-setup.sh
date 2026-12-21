#!/usr/bin/env bash
# One-time hardening + bootstrap of a fresh Ubuntu 22.04/24.04 VPS (x86_64 or arm64, e.g. Oracle Ampere A1). Run ONCE as root (sudo):
#   curl -fsSL https://raw.githubusercontent.com/vitaliitsymbalkb2025-code/CVrepo/main/deploy/server-setup.sh | sudo bash
# (or copy the file over and run it). Idempotent: safe to run again.
#
# Optional env vars:
#   DOMAIN_BASE   default: <public-ip-with-dashes>.sslip.io
#   EXTRA_PUBKEY  one more SSH public key line to authorize for "deploy" (the GitHub Actions deploy key)
#   REPO_URL      default: the public CVrepo
#   MODE=vm       home VM behind Tailscale Funnel: only SSH is opened, Tailscale installed, no Caddy
set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/vitaliitsymbalkb2025-code/CVrepo.git}"
APP_USER=deploy
APP_DIR=/opt/cvapp
BACKUP_DIR=/var/backups/cvapp

[ "$(id -u)" -eq 0 ] || { echo "run as root" >&2; exit 1; }

echo "==> 1/8 packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get upgrade -y
apt-get install -y ufw fail2ban unattended-upgrades git curl ca-certificates cron openssl

echo "==> 2/8 deploy user and SSH keys"
if ! id "$APP_USER" >/dev/null 2>&1; then
  adduser --disabled-password --gecos "" "$APP_USER"
fi
install -d -m 700 -o "$APP_USER" -g "$APP_USER" "/home/$APP_USER/.ssh"
AK="/home/$APP_USER/.ssh/authorized_keys"
touch "$AK"
# Reuse the key given to the provider. Oracle/Ubuntu images keep it in /home/ubuntu (the sudo caller);
# other providers use root. Only real key lines are copied: Oracle's root file starts with a
# forced-command line ("Please login as ubuntu") that would break the deploy user if copied.
for src in "/home/${SUDO_USER:-ubuntu}/.ssh/authorized_keys" /root/.ssh/authorized_keys; do
  if [ -s "$src" ]; then
    grep -E '^(ssh-|ecdsa-|sk-)' "$src" >> "$AK" || true
  fi
done
if [ -n "${EXTRA_PUBKEY:-}" ]; then
  echo "$EXTRA_PUBKEY" >> "$AK"
fi
sort -u "$AK" -o "$AK"
chown "$APP_USER:$APP_USER" "$AK"
chmod 600 "$AK"
# safety net: never lock ourselves out
if ! grep -qE '^(ssh-|ecdsa-)' "$AK"; then
  echo "ERROR: no SSH public key for $APP_USER. Refusing to disable password/root login." >&2
  exit 1
fi
echo "$APP_USER ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/90-deploy
chmod 440 /etc/sudoers.d/90-deploy

echo "==> 3/8 SSH hardening (keys only, no root)"
# 00- prefix: sshd uses the FIRST value it sees, and cloud-init ships 50-cloud-init.conf with PasswordAuthentication yes
cat > /etc/ssh/sshd_config.d/00-hardening.conf <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
PermitRootLogin no
AllowUsers deploy
MaxAuthTries 3
LoginGraceTime 30
X11Forwarding no
EOF
sshd -t
systemctl reload ssh 2>/dev/null || systemctl reload sshd

echo "==> 4/8 firewall (ufw: 22, 80, 443)"
# Oracle Cloud Ubuntu images ship iptables rules (/etc/iptables/rules.v4) that end with REJECT, so 80/443 stay
# closed even when ufw allows them. Drop those REJECT lines and let ufw be the single firewall.
# (Also open 80/443 in the VCN Security List in the Oracle console: see deploy/README.md.)
if [ -f /etc/iptables/rules.v4 ]; then
  cp -n /etc/iptables/rules.v4 /etc/iptables/rules.v4.orig
  sed -i '/-j REJECT/d' /etc/iptables/rules.v4
  iptables-restore < /etc/iptables/rules.v4
  if [ -f /etc/iptables/rules.v6 ]; then
    sed -i '/-j REJECT/d' /etc/iptables/rules.v6
    ip6tables-restore < /etc/iptables/rules.v6 || true
  fi
fi
ufw default deny incoming
ufw default allow outgoing
ufw limit 22/tcp
if [ "${MODE:-}" != "vm" ]; then
  ufw allow 80/tcp
  ufw allow 443/tcp
fi
ufw --force enable

echo "==> 5/8 fail2ban + automatic security updates"
cat > /etc/fail2ban/jail.d/sshd.local <<'EOF'
[sshd]
enabled = true
backend = systemd
maxretry = 4
findtime = 10m
bantime = 1h
EOF
systemctl enable --now fail2ban
systemctl restart fail2ban
dpkg-reconfigure -f noninteractive unattended-upgrades

echo "==> 6/8 swap (small VPS: image builds can run out of RAM) and Docker"
if [ "$(awk '/MemTotal/{print int($2/1024)}' /proc/meminfo)" -lt 3000 ] && ! swapon --show | grep -q .; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo "/swapfile none swap sw 0 0" >> /etc/fstab
fi
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sh
fi
usermod -aG docker "$APP_USER"
systemctl try-restart docker   # re-creates docker's iptables chains after the rules reload above

echo "==> 7/8 application checkout and .env"
if [ "${MODE:-}" = "vm" ]; then
  DOMAIN_BASE="${DOMAIN_BASE:-localhost}"   # unused in vm mode: the public name comes from Tailscale (vm-expose.sh)
  curl -fsSL https://tailscale.com/install.sh | sh
elif [ -z "${DOMAIN_BASE:-}" ]; then
  IP="$(curl -4 -fsS https://api.ipify.org)"
  DOMAIN_BASE="$(echo "$IP" | tr . -).sslip.io"
fi
install -d -o "$APP_USER" -g "$APP_USER" "$APP_DIR"
if [ ! -d "$APP_DIR/.git" ]; then
  sudo -u "$APP_USER" git clone "$REPO_URL" "$APP_DIR"
fi
sudo -u "$APP_USER" env DOMAIN_BASE="$DOMAIN_BASE" MODE="${MODE:-}" "$APP_DIR/deploy/make-env.sh"

echo "==> 8/8 daily database backup (03:15)"
install -d -o "$APP_USER" -g "$APP_USER" "$BACKUP_DIR"
cat > /etc/cron.d/cvapp-backup <<EOF
15 3 * * * $APP_USER $APP_DIR/deploy/backup.sh >> $BACKUP_DIR/backup.log 2>&1
EOF
chmod 644 /etc/cron.d/cvapp-backup

cat <<EOF

DONE. Server is hardened. From now on log in as:  ssh $APP_USER@<server-ip>   (root login is disabled)
KEEP THIS SESSION OPEN and test the new login from another terminal before closing it.

Mode: ${MODE:-vps}   Domain base: $DOMAIN_BASE
(vps mode: https://admin.\$DOMAIN_BASE  https://shop.\$DOMAIN_BASE  https://status.\$DOMAIN_BASE)

Next, as $APP_USER:
  nano $APP_DIR/.env          # LLM_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_ALLOWED_IDS
  $APP_DIR/deploy/deploy.sh   # first start (builds images, takes a few minutes)
  $APP_DIR/deploy/vm-expose.sh   # vm mode only: public HTTPS via Tailscale Funnel
EOF
