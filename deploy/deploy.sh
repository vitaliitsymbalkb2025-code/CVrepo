#!/usr/bin/env bash
# Runs ON THE SERVER as user "deploy" (by hand or from GitHub Actions over SSH).
# Pulls main, rebuilds changed images, restarts, waits until the API is healthy, smoke-tests the proxies.
set -euo pipefail
APP_DIR="${APP_DIR:-/opt/cvapp}"
cd "$APP_DIR"
# compose files: .env may set COMPOSE_FILE (vm mode); default is the plain production stack
if [ -z "${COMPOSE_FILE:-}" ] && [ -f .env ]; then
  COMPOSE_FILE="$(grep -E '^COMPOSE_FILE=' .env | cut -d= -f2- || true)"
fi
export COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
DC="docker compose"

git fetch --quiet origin main
git reset --hard origin/main      # the server never has local edits; .env is untracked and survives

$DC up -d --build --remove-orphans

echo "Waiting for the API to become healthy..."
for i in $(seq 1 40); do
  [ "$($DC ps --format '{{.Health}}' api)" = "healthy" ] && break
  if [ "$i" = 40 ]; then
    echo "API did not become healthy"
    $DC logs --tail 50 api
    exit 1
  fi
  sleep 3
done

# demo data: only once (the seed is idempotent; the flag just avoids re-creating items you deleted on purpose)
if [ ! -f "$HOME/.cvapp-seeded" ]; then
  $DC exec -T api python -m app.seed
  touch "$HOME/.cvapp-seeded"
fi

# smoke tests along the real paths: admin nginx -> api, site nginx -> static (retry: containers were just recreated)
smoke() {
  for _ in $(seq 1 15); do
    $DC exec -T "$1" wget -qO- "$2" > /dev/null 2>&1 && return 0
    sleep 2
  done
  echo "smoke test failed: $1 $2"
  exit 1
}
smoke admin http://127.0.0.1/api/health
smoke site http://127.0.0.1/

docker image prune -f > /dev/null
echo "Deploy OK: $(git rev-parse --short HEAD)"
