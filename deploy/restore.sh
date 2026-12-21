#!/usr/bin/env bash
# Restores a dump made by backup.sh. REPLACES the current database content.
# Usage: deploy/restore.sh /var/backups/cvapp/db-2026-01-01_0315.sql.gz
set -euo pipefail
if [ $# -ne 1 ] || [ ! -f "$1" ]; then
  echo "usage: $0 <dump.sql.gz>" >&2
  exit 2
fi
cd "${APP_DIR:-/opt/cvapp}"
# compose files: .env may set COMPOSE_FILE (vm mode); default is the plain production stack
if [ -z "${COMPOSE_FILE:-}" ] && [ -f .env ]; then
  COMPOSE_FILE="$(grep -E '^COMPOSE_FILE=' .env | cut -d= -f2- || true)"
fi
export COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
DC="docker compose"

read -r -p "This REPLACES the current database with $1. Type 'yes' to continue: " ans
[ "$ans" = "yes" ] || { echo "aborted"; exit 1; }

$DC stop api chat bot
$DC exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"'
gunzip -c "$1" | $DC exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1'
$DC start api chat bot
echo "restored from $1"
