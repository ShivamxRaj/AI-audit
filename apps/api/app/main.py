"""FastAPI application for AI Agent Audit & Accuracy Dashboard (v1)."""
from __future__ import annotations

import json
import sys
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from packages.scorer import classify_run, compute_metrics  # noqa: E402

from .config import settings
from .db import Base, SessionLocal, engine, get_db
from .models import (
    DEFAULT_TENANT_ID,
    AdminAuditLog,
    AgentKey,
    AgentRun,
    AuditCase,
    Dataset,
    RunFeedback,
    ScoreSnapshot,
    User,
)
from .schemas import (
    CreateAgentKeyRequest,
    CreateUserRequest,
    FeedbackRequest,
    LoginRequest,
    RunIngestRequest,
    UserOut,
)
from .security import (
    SESSION_COOKIE_NAME,
    create_session_token,
    generate_agent_key,
    get_current_user,
    hash_password,
    require_agent_key,
    require_role,
    strip_html,
    verify_password,
)
from .v2_routes import router as v2_router


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _recompute_snapshot(
    db: Session,
    agent_id: str,
    agent_version: str,
    dataset_id: str,
    dataset_version: str,
    tenant_id: str = DEFAULT_TENANT_ID,
) -> ScoreSnapshot:
    rows = (
        db.query(AgentRun.outcome_class)
        .join(AuditCase, AgentRun.case_id == AuditCase.case_id)
        .filter(
            AgentRun.tenant_id == tenant_id,
            AgentRun.agent_id == agent_id,
            AgentRun.agent_version == agent_version,
            AuditCase.dataset_id == dataset_id,
            AuditCase.dataset_version == dataset_version,
        )
        .all()
    )
    summary = compute_metrics([r[0] for r in rows])

    snap = (
        db.query(ScoreSnapshot)
        .filter(
            ScoreSnapshot.tenant_id == tenant_id,
            ScoreSnapshot.agent_id == agent_id,
            ScoreSnapshot.agent_version == agent_version,
            ScoreSnapshot.dataset_id == dataset_id,
            ScoreSnapshot.dataset_version == dataset_version,
        )
        .first()
    )
    if snap is None:
        snap = ScoreSnapshot(
            tenant_id=tenant_id,
            agent_id=agent_id,
            agent_version=agent_version,
            dataset_id=dataset_id,
            dataset_version=dataset_version,
            tp=summary.tp,
            fp=summary.fp,
            tn=summary.tn,
            fn=summary.fn,
            unscored=summary.unscored,
            n_scored=summary.n_scored,
            n_total=summary.n_total,
            precision=summary.precision,
            recall=summary.recall,
            fnr=summary.fnr,
            accuracy=summary.accuracy,
            unscored_rate=summary.unscored_rate,
            generated_at=_utcnow(),
        )
        db.add(snap)
    else:
        snap.tp = summary.tp
        snap.fp = summary.fp
        snap.tn = summary.tn
        snap.fn = summary.fn
        snap.unscored = summary.unscored
        snap.n_scored = summary.n_scored
        snap.n_total = summary.n_total
        snap.precision = summary.precision
        snap.recall = summary.recall
        snap.fnr = summary.fnr
        snap.accuracy = summary.accuracy
        snap.unscored_rate = summary.unscored_rate
        snap.generated_at = _utcnow()
    return snap


def _ensure_v2_columns() -> None:
    """Idempotently add v2 tenant columns to existing v1 databases without losing data."""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    with engine.begin() as conn:
        if "users" in tables:
            cols = {c["name"] for c in inspector.get_columns("users")}
            if "tenant_id" not in cols:
                conn.execute(
                    text(
                        f"ALTER TABLE users ADD COLUMN tenant_id VARCHAR(64) NOT NULL "
                        f"DEFAULT '{DEFAULT_TENANT_ID}'"
                    )
                )
            if "email_verified" not in cols:
                conn.execute(
                    text("ALTER TABLE users ADD COLUMN email_verified INTEGER NOT NULL DEFAULT 1")
                )
            # Normalize any legacy placeholder tenant_id to DEFAULT_TENANT_ID
            conn.execute(
                text(
                    f"UPDATE users SET tenant_id = '{DEFAULT_TENANT_ID}' "
                    "WHERE tenant_id = '00000000-0000-0000-0000-000000000001'"
                )
            )
        if "agent_runs" in tables:
            cols = {c["name"] for c in inspector.get_columns("agent_runs")}
            if "tenant_id" not in cols:
                conn.execute(
                    text(
                        f"ALTER TABLE agent_runs ADD COLUMN tenant_id VARCHAR(64) NOT NULL "
                        f"DEFAULT '{DEFAULT_TENANT_ID}'"
                    )
                )
        if "score_snapshots" in tables:
            cols = {c["name"] for c in inspector.get_columns("score_snapshots")}
            if "tenant_id" not in cols:
                conn.execute(
                    text(
                        f"ALTER TABLE score_snapshots ADD COLUMN tenant_id VARCHAR(64) NOT NULL "
                        f"DEFAULT '{DEFAULT_TENANT_ID}'"
                    )
                )
        if "agent_keys" in tables:
            cols = {c["name"] for c in inspector.get_columns("agent_keys")}
            if "tenant_id" not in cols:
                conn.execute(
                    text(
                        f"ALTER TABLE agent_keys ADD COLUMN tenant_id VARCHAR(64) NOT NULL "
                        f"DEFAULT '{DEFAULT_TENANT_ID}'"
                    )
                )


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    _ensure_v2_columns()
    if settings.auto_seed_demo:
        _seed_demo_if_empty()
    yield


def _seed_demo_if_empty() -> None:
    """Populate demo users, fixture-20, and realistic-100 stand-in runs idempotently."""
    import random
    import uuid
    from .seed import seed_cases_from_file
    from apps.standin.standin import build_run_payload

    fixture_path = REPO_ROOT / "ops" / "seed" / "fixture-20.json"
    realistic_path = REPO_ROOT / "ops" / "seed" / "realistic-100.json"

    with SessionLocal() as db:
        if db.query(User).count() == 0:
            demo_users = [
                ("admin@company.local", "Demo Admin", "admin", "AdminLocal123!"),
                ("analyst@company.local", "Demo Analyst", "analyst", "AnalystLocal123!"),
                ("manager@company.local", "Demo Manager", "manager", "ManagerLocal123!"),
            ]
            admin_user: User | None = None
            for email, name, role, password in demo_users:
                u = User(email=email, name=name, role=role, password_hash=hash_password(password))
                db.add(u)
                db.flush()
                if role == "admin":
                    admin_user = u

            if admin_user is not None:
                _raw, prefix, key_hash = generate_agent_key()
                db.add(AgentKey(name="demo-standin", prefix=prefix, key_hash=key_hash, created_by=admin_user.id))

        target_path = realistic_path if realistic_path.is_file() else fixture_path
        if not target_path.is_file():
            db.commit()
            return

        cases = json.loads(target_path.read_text(encoding="utf-8"))
        dataset_id = cases[0]["dataset_id"]
        dataset_version = cases[0]["dataset_version"]

        # Ensure the shared default dataset appears in Datasets/Run Test for all enterprises
        if db.get(Dataset, dataset_id) is None:
            db.add(
                Dataset(
                    id=dataset_id,
                    tenant_id=None,
                    name="Default Benchmark (CIC-IDS2017)",
                    dataset_version=dataset_version,
                    is_default=1,
                    case_count=len(cases),
                    created_by=None,
                )
            )
            db.flush()

        already_seeded = (
            db.query(AuditCase).filter(AuditCase.dataset_id == dataset_id).count() > 0
        )
        if already_seeded:
            db.commit()
            return

        seed_cases_from_file(db, target_path)
        rng = random.Random(42)
        for idx, case in enumerate(cases):
            payload = build_run_payload(
                case=case,
                agent_id="standin",
                agent_version="0.1.0",
                rng=rng,
                fn_rate=0.14,
                fp_rate=0.06,
                unscored_rate=0.04,
                offset_seconds=idx,
            )
            run_id = payload["run_id"] or str(uuid.uuid4())
            if db.get(AgentRun, run_id) is not None:
                continue
            outcome = classify_run(case["gold_label"], payload["predicted_label"], payload["status"])
            db.add(
                AgentRun(
                    run_id=run_id,
                    agent_id=payload["agent_id"],
                    agent_version=payload["agent_version"],
                    case_id=case["case_id"],
                    started_at=payload["started_at"],
                    ended_at=payload["ended_at"],
                    status=payload["status"],
                    predicted_label=payload["predicted_label"],
                    confidence=payload["confidence"],
                    outcome_class=outcome,
                    steps_json=json.dumps(payload["steps"]),
                    evidence_json=json.dumps(payload["evidence"]),
                )
            )
        db.flush()
        _recompute_snapshot(db, "standin", "0.1.0", dataset_id, dataset_version)
        db.commit()


app = FastAPI(title="AI Agent Audit & Accuracy Dashboard API", version="1.0.0", lifespan=lifespan)
app.include_router(v2_router)


@app.middleware("http")
async def security_headers_and_size_limit(request: Request, call_next):
    if request.method == "POST" and request.url.path == "/api/v1/runs":
        body = await request.body()
        if len(body) > settings.max_ingest_bytes:
            return JSONResponse(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                content={"detail": f"Payload exceeds {settings.max_ingest_bytes} bytes"},
            )
    response = await call_next(request)
    if request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "img-src 'self' data: https://landrick-shreethemes.vercel.app; "
        "frame-ancestors 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/ready")
def ready(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ready"}


@app.post("/api/v1/auth/login", response_model=UserOut)
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    now = _utcnow()
    if user.locked_until is not None:
        locked_until = (
            user.locked_until.replace(tzinfo=timezone.utc)
            if user.locked_until.tzinfo is None
            else user.locked_until
        )
        if locked_until > now:
            raise HTTPException(status_code=status.HTTP_423_LOCKED, detail="Account temporarily locked")

    if not verify_password(payload.password, user.password_hash):
        user.failed_attempts += 1
        if user.failed_attempts >= settings.max_failed_logins:
            user.locked_until = now + timedelta(seconds=settings.lockout_seconds)
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    user.failed_attempts = 0
    user.locked_until = None
    db.commit()

    if getattr(user, "email_verified", 1) != 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Please verify your email address before signing in.",
        )

    token = create_session_token(user.id)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.session_ttl_seconds,
    )
    return UserOut(id=user.id, email=user.email, name=user.name, role=user.role)  # type: ignore[arg-type]


@app.post("/api/v1/auth/logout")
def logout(response: Response):
    response.delete_cookie(key=SESSION_COOKIE_NAME)
    return {"status": "logged_out"}


@app.get("/api/v1/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return UserOut(id=user.id, email=user.email, name=user.name, role=user.role)  # type: ignore[arg-type]


@app.post("/api/v1/runs", status_code=status.HTTP_201_CREATED)
def ingest_run(
    payload: RunIngestRequest,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    agent_key: AgentKey = Depends(require_agent_key),
    db: Session = Depends(get_db),
):
    effective_run_id = idempotency_key or payload.run_id
    existing = db.get(AgentRun, effective_run_id)
    if existing is not None:
        if existing.tenant_id != agent_key.tenant_id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Run ID already exists")
        response.status_code = status.HTTP_200_OK
        return {"run_id": existing.run_id, "outcome_class": existing.outcome_class, "idempotent": True}

    case = db.get(AuditCase, payload.case_id) if payload.case_id else None
    gold_label = case.gold_label if case else None
    outcome_class = classify_run(gold_label, payload.predicted_label, payload.status)

    sanitized_steps = [
        {
            "seq": s.seq,
            "type": strip_html(s.type),
            "name": strip_html(s.name),
            "detail": strip_html(s.detail),
        }
        for s in payload.steps
    ]
    sanitized_evidence = [
        {"claim": strip_html(e.claim), "source_ref": strip_html(e.source_ref)}
        for e in payload.evidence
    ]

    run = AgentRun(
        run_id=effective_run_id,
        tenant_id=agent_key.tenant_id,
        agent_id=payload.agent_id,
        agent_version=payload.agent_version,
        case_id=case.case_id if case else None,
        started_at=payload.started_at,
        ended_at=payload.ended_at,
        status=payload.status,
        predicted_label=payload.predicted_label,
        confidence=payload.confidence,
        outcome_class=outcome_class,
        steps_json=json.dumps(sanitized_steps),
        evidence_json=json.dumps(sanitized_evidence),
    )
    db.add(run)
    db.flush()

    if case is not None:
        _recompute_snapshot(
            db,
            agent_id=payload.agent_id,
            agent_version=payload.agent_version,
            dataset_id=case.dataset_id,
            dataset_version=case.dataset_version,
            tenant_id=agent_key.tenant_id,
        )

    db.commit()
    return {"run_id": run.run_id, "outcome_class": run.outcome_class, "idempotent": False}


@app.get("/api/v1/runs")
def list_runs(
    outcome_class: str | None = Query(default=None),
    case_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(require_role("analyst", "manager", "admin")),
    db: Session = Depends(get_db),
):
    q = (
        db.query(AgentRun, AuditCase.gold_label)
        .outerjoin(AuditCase, AgentRun.case_id == AuditCase.case_id)
        .filter(AgentRun.tenant_id == user.tenant_id)
    )
    if outcome_class:
        q = q.filter(AgentRun.outcome_class == outcome_class)
    if case_id:
        q = q.filter(AgentRun.case_id.contains(case_id))

    total = q.count()
    rows = q.order_by(AgentRun.started_at.desc()).offset(offset).limit(limit).all()

    items = [
        {
            "run_id": r.run_id,
            "agent_id": r.agent_id,
            "agent_version": r.agent_version,
            "case_id": r.case_id,
            "started_at": r.started_at,
            "status": r.status,
            "predicted_label": r.predicted_label,
            "gold_label": gold,
            "outcome_class": r.outcome_class,
        }
        for r, gold in rows
    ]
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@app.get("/api/v1/runs/{run_id}")
def get_run_detail(
    run_id: str,
    user: User = Depends(require_role("analyst", "manager", "admin")),
    db: Session = Depends(get_db),
):
    run = (
        db.query(AgentRun)
        .filter(AgentRun.run_id == run_id, AgentRun.tenant_id == user.tenant_id)
        .first()
    )
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")

    case = db.get(AuditCase, run.case_id) if run.case_id else None
    feedback = (
        db.query(RunFeedback)
        .filter(RunFeedback.run_id == run_id)
        .order_by(RunFeedback.created_at.desc())
        .all()
    )

    return {
        "run_id": run.run_id,
        "agent_id": run.agent_id,
        "agent_version": run.agent_version,
        "case_id": run.case_id,
        "started_at": run.started_at,
        "ended_at": run.ended_at,
        "status": run.status,
        "predicted_label": run.predicted_label,
        "confidence": run.confidence,
        "gold_label": case.gold_label if case else None,
        "outcome_class": run.outcome_class,
        "input": (
            {
                "channel": case.channel,
                "title": case.title,
                "body": case.body,
                "occurred_at": case.occurred_at,
            }
            if case
            else None
        ),
        "steps": json.loads(run.steps_json),
        "evidence": json.loads(run.evidence_json),
        "feedback": [
            {
                "id": fb.id,
                "user_name": fb.user_name,
                "verdict": fb.verdict,
                "comment": fb.comment,
                "created_at": fb.created_at.isoformat(),
            }
            for fb in feedback
        ],
    }


@app.post("/api/v1/runs/{run_id}/feedback", status_code=status.HTTP_201_CREATED)
def submit_feedback(
    run_id: str,
    payload: FeedbackRequest,
    user: User = Depends(require_role("analyst", "manager", "admin")),
    db: Session = Depends(get_db),
):
    run = (
        db.query(AgentRun)
        .filter(AgentRun.run_id == run_id, AgentRun.tenant_id == user.tenant_id)
        .first()
    )
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")

    fb = RunFeedback(
        run_id=run_id,
        user_id=user.id,
        user_name=user.name,
        verdict=payload.verdict,
        comment=strip_html(payload.comment) if payload.comment else None,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return {
        "id": fb.id,
        "run_id": fb.run_id,
        "user_name": fb.user_name,
        "verdict": fb.verdict,
        "comment": fb.comment,
        "created_at": fb.created_at.isoformat(),
    }


@app.get("/api/v1/metrics")
def get_metrics(
    user: User = Depends(require_role("analyst", "manager", "admin")),
    db: Session = Depends(get_db),
):
    snap = (
        db.query(ScoreSnapshot)
        .filter(ScoreSnapshot.tenant_id == user.tenant_id)
        .order_by(ScoreSnapshot.generated_at.desc())
        .first()
    )
    if not snap:
        return {
            "agent_id": None,
            "agent_version": None,
            "dataset_id": None,
            "dataset_version": None,
            "tp": 0,
            "fp": 0,
            "tn": 0,
            "fn": 0,
            "unscored": 0,
            "n_scored": 0,
            "n_total": 0,
            "precision": None,
            "recall": None,
            "fnr": None,
            "accuracy": None,
            "unscored_rate": None,
            "generated_at": None,
        }
    return {
        "agent_id": snap.agent_id,
        "agent_version": snap.agent_version,
        "dataset_id": snap.dataset_id,
        "dataset_version": snap.dataset_version,
        "tp": snap.tp,
        "fp": snap.fp,
        "tn": snap.tn,
        "fn": snap.fn,
        "unscored": snap.unscored,
        "n_scored": snap.n_scored,
        "n_total": snap.n_total,
        "precision": snap.precision,
        "recall": snap.recall,
        "fnr": snap.fnr,
        "accuracy": snap.accuracy,
        "unscored_rate": snap.unscored_rate,
        "generated_at": snap.generated_at.isoformat(),
    }


@app.get("/api/v1/missed-attacks")
def get_missed_attacks(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(require_role("analyst", "manager", "admin")),
    db: Session = Depends(get_db),
):
    q = (
        db.query(AgentRun, AuditCase)
        .join(AuditCase, AgentRun.case_id == AuditCase.case_id)
        .filter(AgentRun.tenant_id == user.tenant_id, AgentRun.outcome_class == "FN")
    )
    total = q.count()
    rows = q.order_by(AgentRun.started_at.desc()).offset(offset).limit(limit).all()
    return {
        "items": [
            {
                "run_id": r.run_id,
                "case_id": r.case_id,
                "title": c.title,
                "attack_family": c.attack_family,
                "agent_id": r.agent_id,
                "agent_version": r.agent_version,
                "started_at": r.started_at,
                "predicted_label": r.predicted_label,
                "gold_label": c.gold_label,
                "outcome_class": r.outcome_class,
            }
            for r, c in rows
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@app.post("/api/v1/admin/users", status_code=status.HTTP_201_CREATED, response_model=UserOut)
def admin_create_user(
    payload: CreateUserRequest,
    admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already exists")
    user = User(
        tenant_id=admin.tenant_id,
        email=payload.email,
        name=payload.name,
        role=payload.role,
        email_verified=1,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.flush()
    db.add(
        AdminAuditLog(
            actor_user_id=admin.id,
            action="create_user",
            target_id=user.id,
            detail=f"created {user.email} with role {user.role}",
        )
    )
    db.commit()
    return UserOut(id=user.id, email=user.email, name=user.name, role=user.role)  # type: ignore[arg-type]


@app.post("/api/v1/admin/agent-keys", status_code=status.HTTP_201_CREATED)
def admin_create_agent_key(
    payload: CreateAgentKeyRequest,
    admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    raw_key, prefix, key_hash = generate_agent_key()
    key = AgentKey(
        tenant_id=admin.tenant_id,
        name=payload.name,
        prefix=prefix,
        key_hash=key_hash,
        created_by=admin.id,
    )
    db.add(key)
    db.flush()
    db.add(
        AdminAuditLog(
            actor_user_id=admin.id,
            action="create_agent_key",
            target_id=key.id,
            detail=f"created key {key.name} ({prefix})",
        )
    )
    db.commit()
    return {"id": key.id, "name": key.name, "prefix": key.prefix, "key": raw_key}


@app.get("/api/v1/admin/agent-keys")
def admin_list_agent_keys(
    admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    keys = (
        db.query(AgentKey)
        .filter(AgentKey.tenant_id == admin.tenant_id)
        .order_by(AgentKey.created_at.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": k.id,
                "name": k.name,
                "prefix": k.prefix,
                "revoked_at": k.revoked_at.isoformat() if k.revoked_at else None,
                "created_at": k.created_at.isoformat(),
            }
            for k in keys
        ]
    }


@app.post("/api/v1/admin/agent-keys/{key_id}/revoke")
def admin_revoke_agent_key(
    key_id: str,
    admin: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    key = (
        db.query(AgentKey)
        .filter(AgentKey.id == key_id, AgentKey.tenant_id == admin.tenant_id)
        .first()
    )
    if not key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Key not found")
    key.revoked_at = _utcnow()
    db.add(
        AdminAuditLog(
            actor_user_id=admin.id,
            action="revoke_agent_key",
            target_id=key.id,
            detail=f"revoked key {key.name} ({key.prefix})",
        )
    )
    db.commit()
    return {"id": key.id, "revoked": True}


_WEB_DIST_DIR = REPO_ROOT / "apps" / "web" / "dist"
if settings.serve_web_dist and _WEB_DIST_DIR.is_dir():
    _INDEX_FILE = _WEB_DIST_DIR / "index.html"
    app.mount("/assets", StaticFiles(directory=str(_WEB_DIST_DIR / "assets")), name="web-assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")
        candidate = (_WEB_DIST_DIR / full_path).resolve()
        if (
            full_path
            and candidate.is_file()
            and str(candidate).startswith(str(_WEB_DIST_DIR.resolve()))
        ):
            return FileResponse(candidate)
        return FileResponse(_INDEX_FILE)
