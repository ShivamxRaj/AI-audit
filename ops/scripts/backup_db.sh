#!/usr/bin/env bash
set -euo pipefail

# Daily Postgres backup script for AI Agent Audit (Requirements §4).
# Usage: ./ops/scripts/backup_db.sh [backup_dir]
# Configure cron on VM:
#   0 2 * * * /opt/ai-audit/ops/scripts/backup_db.sh /var/backups/ai-audit

BACKUP_DIR="${1:-./backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
COMPOSE_FILE="${COMPOSE_FILE:-ops/compose/demo.yml}"
ENV_FILE="${ENV_FILE:-ops/demo.env}"
POSTGRES_USER="${POSTGRES_USER:-audit}"
POSTGRES_DB="${POSTGRES_DB:-audit_v1}"
OUT_FILE="${BACKUP_DIR}/audit_${STAMP}.sql.gz"

mkdir -p "${BACKUP_DIR}"

docker compose -f "${COMPOSE_FILE}" --env-file "${ENV_FILE}" \
  exec -T db pg_dump -U "${POSTGRES_USER}" "${POSTGRES_DB}" | gzip > "${OUT_FILE}"

# Basic integrity check
gzip -t "${OUT_FILE}"

# Retain last 14 days locally
find "${BACKUP_DIR}" -name "audit_*.sql.gz" -type f -mtime +14 -delete

echo "Backup saved and verified: ${OUT_FILE}"
