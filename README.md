# AI Agent Audit & Accuracy Dashboard (Web v1)

Independent web scorecard and audit trail for AI security agents — built per `AI Agent Audit Roadmap.pdf`.

## Structure
- `packages/schema` — JSON Schema (`schema_version: 1`) + shared Python types
- `packages/scorer` — Pure scoring library (`classify_run`, `compute_metrics`) with exhaustive `pytest` suite
- `apps/api` — FastAPI backend, Argon2id auth, API-enforced RBAC (`analyst`, `manager`, `admin`), HTML stripping, score snapshots
- `apps/standin` — Configurable stand-in fixture agent (`POST /api/v1/runs`)
- `apps/web` — React + TypeScript + Vite SPA (6 pages: Login, Run List, Run Detail + Feedback, Metrics, Missed Attacks, Admin)
- `ops/seed` — `fixture-20.json`, `convert_dataset.py` (CIC-IDS2017 stratified sampler), `bootstrap_local.py`, `export_handcount.py`
- `ops/compose` — `local.yml` (Postgres 16 + API + Web)

## Local Quickstart
```powershell
# 1. Run all tests
python -m pytest -v packages/scorer/tests apps/api/tests apps/standin/tests ops/seed/test_convert_dataset.py

# 2. Seed local SQLite DB + dev users + agent key
python ops/seed/bootstrap_local.py

# 3. Start Backend API
python -m uvicorn apps.api.app.main:app --host 0.0.0.0 --port 8000

# 4. Post 20 stand-in runs (use key printed by step 2)
python apps/standin/standin.py --agent-key <AGENT_KEY>

# 5. Start Frontend UI
cd apps/web
npm install
npm run dev -- --host --port 5173
```

## Deploy to Render (Free Preview)
1. Push this repo to GitHub (keep it **Private**).
2. In Render Dashboard: **New + → Blueprint** → connect your repo (`render.yaml` is auto-detected).
3. Once live, open the service **Shell** in Render and run:
   ```bash
   python ops/seed/bootstrap_local.py
   python apps/standin/standin.py --api-url http://127.0.0.1:${PORT:-8000} --agent-key <AGENT_KEY>
   ```
   *(Change default passwords immediately after first login via Admin or DB.)*
