#!/usr/bin/env bash
# Daily PostgreSQL dump with rotation. Runs on the server (cron: /etc/cron.d/cvapp-backup).
set -euo pipefail
APP_DIR="${APP_DIR:-/opt/cvapp}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/cvapp}"
KEEP_DAYS="${KEEP_DAYS:-14}"

cd "$APP_DIR"
# compose files: .env may set COMPOSE_FILE (vm mode); default is the plain production stack
if [ -z "${COMPOSE_FILE:-}" ] && [ -f .env ]; then
  COMPOSE_FILE="$(grep -E '^COMPOSE_FILE=' .env | cut -d= -f2- || true)"
fi
export COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
DC="docker compose"
mkdir -p "$BACKUP_DIR"
out="$BACKUP_DIR/db-$(date +%F_%H%M).sql.gz"

$DC exec -T db \
  sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner' | gzip > "$out.tmp"

# a dump that is empty or not valid gzip is worse than none: fail loudly BEFORE rotating good files away
if ! gzip -t "$out.tmp" || [ "$(stat -c %s "$out.tmp")" -lt 500 ]; then
  echo "backup failed or suspiciously small: $out.tmp" >&2
  exit 1
fi
mv "$out.tmp" "$out"

find "$BACKUP_DIR" -name 'db-*.sql.gz' -mtime +"$KEEP_DAYS" -delete
echo "backup ok: $out ($(du -h "$out" | cut -f1))"
