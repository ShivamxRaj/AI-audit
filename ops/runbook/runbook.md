# AI Agent Audit & Accuracy Dashboard — Operations Runbook (v1)

## 1. Architecture Diagram & Container Names
- `caddy` (`caddy:2-alpine`): Reverse proxy on `:80` / `:443`
- `app` (`Dockerfile.render`): FastAPI backend + built React SPA (`SERVE_WEB_DIST=true`)
- `db` (`postgres:16-alpine`): System of record (internal compose network only — never exposed publicly)

## 2. How to Obtain / Configure Secrets
Secrets live **only** on the VM at `ops/demo.env` (`chmod 600 ops/demo.env`). Never commit `ops/demo.env` to git:
```bash
POSTGRES_USER=audit
POSTGRES_PASSWORD=<strong-random-password>
POSTGRES_DB=audit_v1
SESSION_SECRET=<64-char-hex-secret>
COOKIE_SECURE=true
AUTO_SEED_DEMO=true
SITE_ADDRESS=13.127.67.103.sslip.io
```

## 3. Deploy & Rollback
```bash
# Deploy
bash ops/scripts/deploy.sh $(git rev-parse --short HEAD)

# Rollback to a previous git sha
bash ops/scripts/rollback.sh <previous-sha>
```

## 4. Backup & Restore
```bash
# Manual backup (copy the dump off the VM to secure storage)
docker compose --env-file ops/demo.env -f ops/compose/demo.yml exec -T db \
  pg_dump -U audit audit_v1 > backup.sql

# Restore into a fresh DB
cat backup.sql | docker compose --env-file ops/demo.env -f ops/compose/demo.yml exec -T db \
  psql -U audit audit_v1
```

## 5. Re-seed `fixture-20` & `realistic-100`
When `AUTO_SEED_DEMO=true`, the API automatically seeds users, `realistic-100.json`, and 100 stand-in runs once on startup. To re-run manually:
```bash
docker compose --env-file ops/demo.env -f ops/compose/demo.yml exec app \
  python ops/seed/bootstrap_local.py
```

## 6. Rotate an Agent Key
1. Log in as `admin` → open **Admin Console**.
2. Create a new key (**Add Key**), update the agent config, then click **Revoke** on the old key.

## 7. Create a User & Set a Role
1. Log in as `admin` → open **Admin Console** → **Create User** (`Analyst`, `Manager`, or `Admin`).

## 8. Smoke Commands
```bash
curl -sf http://127.0.0.1/api/health
curl -sf http://127.0.0.1/api/ready
```

## 9. "Scores Disagree With a Spreadsheet" Procedure
1. Export the 20-row CSV: `python ops/seed/export_handcount.py`
2. Compare counts against `GET /api/v1/metrics`.
3. If the scorer matches the CSV, the dispute is about labels or narrative. Otherwise treat any scorer bug as a release-blocker.

## 10. Who to Call
- Platform / VM owner: *(fill name & contact on Day 1)*
- Project owner / Intern: Shivam Raj (`ShivamxRaj/AI-audit`)
