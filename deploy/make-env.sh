#!/usr/bin/env bash
# Creates .env from .env.example with freshly generated secrets. Never overwrites an existing .env.
# Usage: DOMAIN_BASE=203-0-113-10.sslip.io deploy/make-env.sh
set -euo pipefail
cd "$(dirname "$0")/.."

if [ -f .env ]; then
  echo ".env already exists, leaving it alone."
  exit 0
fi
: "${DOMAIN_BASE:?set DOMAIN_BASE, e.g. 203-0-113-10.sslip.io (MODE=vm: any placeholder)}"

cp .env.example .env
chmod 600 .env

set_var() { sed -i "s|^$1=.*|$1=$2|" .env; }
# hex only: these values end up inside a database URL, so no special characters
set_var POSTGRES_PASSWORD "$(openssl rand -hex 24)"
set_var API_SECRET_KEY "$(openssl rand -hex 32)"
set_var API_ADMIN_TOKEN "$(openssl rand -hex 32)"
set_var ADMIN_PASSWORD "$(openssl rand -hex 12)"
set_var SITE_URL "https://shop.${DOMAIN_BASE}"
set_var PUBLIC_BASE_URL "https://shop.${DOMAIN_BASE}"
printf '\n# --- Production (deploy/) ---\nDOMAIN_BASE=%s\n' "$DOMAIN_BASE" >> .env
if [ "${MODE:-}" = "vm" ]; then
  # home VM behind Tailscale Funnel: no Caddy, localhost-only ports (see docker-compose.vm.yml)
  echo "COMPOSE_FILE=docker-compose.prod.yml:docker-compose.vm.yml" >> .env
fi

echo ".env created. Still to fill in by hand: LLM_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_ALLOWED_IDS."
echo "The admin panel password is in .env (ADMIN_PASSWORD)."
