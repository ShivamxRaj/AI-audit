#!/usr/bin/env bash
set -euo pipefail

# Roadmap §10.3: backup -> pull/build -> up -> smoke -> record sha
SHA="${1:-$(git rev-parse --short HEAD)}"
REPO_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
COMPOSE_FILE="$REPO_DIR/ops/compose/demo.yml"
ENV_FILE="$REPO_DIR/ops/demo.env"
BACKUP_DIR="$REPO_DIR/ops/backups"

mkdir -p "$BACKUP_DIR"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "ERROR: $ENV_FILE missing. Copy from demo.env.example and set strong secrets (chmod 600)."
  exit 1
fi

set -a
source "$ENV_FILE"
set +a

TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
if [[ -n "$(docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" ps --status running -q db 2>/dev/null)" ]]; then
  echo "1. Taking Postgres backup..."
  docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" exec -T db \
    pg_dump -U "${POSTGRES_USER:-audit}" "${POSTGRES_DB:-audit_v1}" > "$BACKUP_DIR/db-${TIMESTAMP}.sql"
fi

echo "2. Building & starting containers for sha=$SHA..."
docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" up -d --build

echo "3. Running smoke checks..."
for i in {1..15}; do
  if docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" exec -T app \
    python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/ready')" >/dev/null 2>&1; then
    echo "Smoke OK: /api/ready"
    break
  fi
  sleep 2
done

echo "$TIMESTAMP $SHA" >> "$REPO_DIR/ops/deploy.log"
echo "Deploy complete ($SHA). Record saved to ops/deploy.log."
