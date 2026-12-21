#!/usr/bin/env bash
# HOME-VM MODE: publish the stack on the internet through Tailscale Funnel (no open inbound ports, no public IP).
# Run on the server as user "deploy". The first run prints a login URL: open it in a browser and sign in.
#   https://<host>.<tailnet>.ts.net          -> concept site   (localhost:8081)
#   https://<host>.<tailnet>.ts.net:8443     -> admin panel    (localhost:8080)
#   https://<host>.<tailnet>.ts.net:10000    -> Uptime Kuma    (localhost:3001)
# (Funnel allows only ports 443, 8443 and 10000, hence ports instead of subdomains.)
set -euo pipefail
cd "${APP_DIR:-/opt/cvapp}"

if ! tailscale status >/dev/null 2>&1; then
  sudo tailscale up --hostname="${TS_HOSTNAME:-cv-demo}"   # prints the login URL and waits
fi

HOST="$(tailscale status --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))')"
echo "Tailscale host: $HOST"

sudo tailscale funnel --bg --https=443   http://127.0.0.1:8081
sudo tailscale funnel --bg --https=8443  http://127.0.0.1:8080
sudo tailscale funnel --bg --https=10000 http://127.0.0.1:3001

# payment return links, the Prom.ua feed and the webhook prefix must point at the public site address
sed -i "s|^SITE_URL=.*|SITE_URL=https://${HOST}|; s|^PUBLIC_BASE_URL=.*|PUBLIC_BASE_URL=https://${HOST}|" .env
docker compose up -d api chat bot   # re-read .env

cat <<MSG

Site:   https://${HOST}
Admin:  https://${HOST}:8443
Status: https://${HOST}:10000   (create the Uptime Kuma admin account NOW: the first visitor becomes admin)
MSG
