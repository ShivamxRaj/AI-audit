"""Multi-enterprise v2 API routes: signup, email verification, datasets, AI providers, jobs, and comparison."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import secrets
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from packages.scorer import compute_metrics  # noqa: E402

from .config import settings
from .crypto import encrypt_api_key, key_prefix
from .db import get_db
from .mailer import email_provider_configured, send_password_reset_email, send_verification_email
from .models import (
    AIProvider,
    AgentRun,
    AuditCase,
    Dataset,
    EmailVerificationToken,
    Enterprise,
    PasswordResetToken,
    TestJob,
    User,
)
from .security import get_current_user, hash_password, require_role, strip_html
from .ssrf import validate_external_https_url

router = APIRouter(prefix="/api/v1", tags=["v2"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _sha256(val: str) -> str:
    return hashlib.sha256(val.encode("utf-8")).hexdigest()


class SignupRequest(BaseModel):
    enterprise_name: str = Field(min_length=2, max_length=160)
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=10)


class ResendVerificationRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10)
    new_password: str = Field(min_length=8, max_length=128)


class CreateAIProviderRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    provider: str = Field(pattern="^(deepseek|openai|custom_https)$")
    model: str = Field(min_length=1, max_length=128)
    endpoint_url: str = Field(min_length=8, max_length=512)
    api_key: str = Field(min_length=8, max_length=512)


class JobEstimateRequest(BaseModel):
    dataset_id: str = Field(min_length=1)
    provider_ids: list[str] = Field(min_length=1)


@router.post("/auth/signup", status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    enterprise = Enterprise(name=payload.enterprise_name.strip())
    db.add(enterprise)
    db.flush()

    user = User(
        tenant_id=enterprise.id,
        email=email,
        name=payload.name.strip(),
        role="admin",
        email_verified=0,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.flush()

    raw_token = secrets.token_urlsafe(24)
    db.add(
        EmailVerificationToken(
            user_id=user.id,
            token_hash=_sha256(raw_token),
            expires_at=_utcnow() + timedelta(minutes=30),
        )
    )
    db.commit()
    email_sent = send_verification_email(user.email, raw_token)
    return {
        "enterprise_id": enterprise.id,
        "user_id": user.id,
        "email": user.email,
        "email_verified": False,
        "email_sent": email_sent,
        "expires_in_minutes": 30,
        "verification_token_dev_only": None if email_provider_configured() else raw_token,
    }


@router.post("/auth/resend-verification")
def resend_verification(payload: ResendVerificationRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user:
        # Don't leak whether email exists
        return {"sent": True, "message": "If this account exists and is unverified, a new link was sent."}
    if user.email_verified == 1:
        return {"sent": False, "already_verified": True, "message": "Email is already verified."}

    now = _utcnow()
    one_hour_ago = now - timedelta(hours=1)
    recent_tokens = (
        db.query(EmailVerificationToken)
        .filter(
            EmailVerificationToken.user_id == user.id,
            EmailVerificationToken.created_at >= one_hour_ago,
        )
        .order_by(EmailVerificationToken.created_at.desc())
        .all()
    )
    if recent_tokens:
        latest = recent_tokens[0].created_at
        if latest.tzinfo is None:
            latest = latest.replace(tzinfo=timezone.utc)
        if (now - latest).total_seconds() < 60:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Please wait 60 seconds before requesting another verification email.",
            )
    if len(recent_tokens) >= 3:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Maximum 3 verification emails per hour reached. Please try again later.",
        )

    raw_token = secrets.token_urlsafe(24)
    db.add(
        EmailVerificationToken(
            user_id=user.id,
            token_hash=_sha256(raw_token),
            expires_at=now + timedelta(minutes=30),
        )
    )
    db.commit()
    email_sent = send_verification_email(user.email, raw_token)
    return {
        "sent": True,
        "email_sent": email_sent,
        "expires_in_minutes": 30,
        "verification_token_dev_only": None if email_provider_configured() else raw_token,
    }


@router.post("/auth/verify-email")
def verify_email(payload: VerifyEmailRequest, db: Session = Depends(get_db)):
    token_hash = _sha256(payload.token.strip())
    record = db.query(EmailVerificationToken).filter(EmailVerificationToken.token_hash == token_hash).first()
    if not record or record.used_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or used token")

    exp = record.expires_at.replace(tzinfo=timezone.utc) if record.expires_at.tzinfo is None else record.expires_at
    if exp < _utcnow():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Verification token expired")

    user = db.get(User, record.user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    user.email_verified = 1
    record.used_at = _utcnow()
    db.commit()
    return {"verified": True, "email": user.email}


@router.post("/auth/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    neutral_msg = "If an account exists for this email, a password reset link has been sent."
    if not user:
        return {"sent": True, "email_sent": False, "message": neutral_msg, "reset_token_dev_only": None}

    now = _utcnow()
    one_hour_ago = now - timedelta(hours=1)
    recent_tokens = (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.created_at >= one_hour_ago,
        )
        .order_by(PasswordResetToken.created_at.desc())
        .all()
    )
    if recent_tokens:
        latest = recent_tokens[0].created_at
        if latest.tzinfo is None:
            latest = latest.replace(tzinfo=timezone.utc)
        if (now - latest).total_seconds() < 60:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Please wait 60 seconds before requesting another password reset email.",
            )
    if len(recent_tokens) >= 3:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Maximum 3 password reset requests per hour reached. Please try again later.",
        )

    raw_token = secrets.token_urlsafe(24)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=_sha256(raw_token),
            expires_at=now + timedelta(minutes=30),
        )
    )
    db.commit()
    email_sent = send_password_reset_email(user.email, raw_token)
    return {
        "sent": True,
        "email_sent": email_sent,
        "expires_in_minutes": 30,
        "message": neutral_msg,
        "reset_token_dev_only": None if email_provider_configured() else raw_token,
    }


@router.post("/auth/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    token_hash = _sha256(payload.token.strip())
    record = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == token_hash).first()
    if not record or record.used_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or already used reset token")

    exp = record.expires_at.replace(tzinfo=timezone.utc) if record.expires_at.tzinfo is None else record.expires_at
    if exp < _utcnow():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token has expired")

    user = db.get(User, record.user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    now = _utcnow()
    user.password_hash = hash_password(payload.new_password)
    user.failed_attempts = 0
    user.locked_until = None
    record.used_at = now

    # Invalidate any other outstanding unused reset tokens for this user
    (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.id != record.id,
        )
        .update({PasswordResetToken.used_at: now}, synchronize_session=False)
    )
    db.commit()
    return {"reset": True, "email": user.email}


def _parse_dataset_bytes(filename: str, raw: bytes) -> list[dict]:
    if len(raw) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Upload exceeds {settings.max_upload_bytes} bytes",
        )
    text = raw.decode("utf-8", errors="replace")
    lower = filename.lower()
    rows: list[dict] = []

    if lower.endswith(".csv"):
        reader = csv.DictReader(io.StringIO(text))
        for r in reader:
            rows.append({k.strip(): (v.strip() if isinstance(v, str) else "") for k, v in r.items() if k})
    elif lower.endswith(".jsonl"):
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only .csv or .jsonl files allowed")

    if not rows:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Dataset file is empty")

    validated: list[dict] = []
    for idx, row in enumerate(rows, start=1):
        cid = str(row.get("case_id", "")).strip()
        title = str(row.get("title", "")).strip()
        body = str(row.get("body", "")).strip()
        gold = str(row.get("gold_label", "")).strip().lower()
        if not cid or not title or not body or gold not in {"attack", "benign"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Row {idx} invalid: requires case_id, title, body, gold_label in {{attack, benign}}",
            )
        validated.append(
            {
                "case_id": cid,
                "title": strip_html(title),
                "body": strip_html(body),
                "gold_label": gold,
                "attack_family": str(row.get("attack_family")).strip() if row.get("attack_family") else None,
            }
        )
    return validated


@router.get("/datasets")
def list_datasets(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Dataset)
        .filter(or_(Dataset.tenant_id == user.tenant_id, Dataset.is_default == 1))
        .order_by(Dataset.is_default.desc(), Dataset.created_at.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": d.id,
                "name": d.name,
                "dataset_version": d.dataset_version,
                "is_default": bool(d.is_default),
                "case_count": d.case_count,
                "created_at": d.created_at.isoformat(),
            }
            for d in rows
        ]
    }


@router.post("/datasets/upload", status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    name: str = Form(..., min_length=1, max_length=160),
    file: UploadFile = File(...),
    user: User = Depends(require_role("admin", "analyst")),
    db: Session = Depends(get_db),
):
    raw = await file.read()
    parsed = _parse_dataset_bytes(file.filename or "upload.csv", raw)

    ds_id = str(uuid.uuid4())
    version = _utcnow().strftime("%Y-%m-%d.1")
    ds = Dataset(
        id=ds_id,
        tenant_id=user.tenant_id,
        name=strip_html(name.strip()),
        dataset_version=version,
        is_default=0,
        case_count=len(parsed),
        created_by=user.id,
    )
    db.add(ds)
    for row in parsed:
        # Prefix with tenant/dataset id internally to prevent cross-tenant case_id PK collisions
        scoped_case_id = f"{ds_id[:8]}:{row['case_id']}"
        db.add(
            AuditCase(
                case_id=scoped_case_id,
                dataset_id=ds_id,
                dataset_version=version,
                gold_label=row["gold_label"],
                attack_family=row["attack_family"],
                mitre_technique_id=None,
                channel="upload",
                title=row["title"],
                body=row["body"],
                occurred_at=_utcnow().isoformat(),
                license="enterprise-uploaded",
            )
        )
    db.commit()
    return {"id": ds.id, "name": ds.name, "case_count": ds.case_count, "dataset_version": ds.dataset_version}


@router.delete("/datasets/{dataset_id}")
def delete_dataset(
    dataset_id: str,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.tenant_id == user.tenant_id).first()
    if not ds or ds.is_default == 1:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
    db.query(AuditCase).filter(AuditCase.dataset_id == ds.id).delete()
    db.delete(ds)
    db.commit()
    return {"deleted": True, "id": dataset_id}


@router.get("/ai-providers")
def list_ai_providers(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(AIProvider)
        .filter(AIProvider.tenant_id == user.tenant_id)
        .order_by(AIProvider.created_at.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": p.id,
                "name": p.name,
                "provider": p.provider,
                "model": p.model,
                "endpoint_url": p.endpoint_url,
                "key_prefix": p.key_prefix,
                "created_at": p.created_at.isoformat(),
            }
            for p in rows
        ]
    }


@router.post("/ai-providers", status_code=status.HTTP_201_CREATED)
def create_ai_provider(
    payload: CreateAIProviderRequest,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    try:
        # Resolve DNS=False in pure unit tests? Validate strictly with scheme + IP checks.
        safe_url = validate_external_https_url(payload.endpoint_url, resolve_dns=False)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    p = AIProvider(
        tenant_id=user.tenant_id,
        name=strip_html(payload.name.strip()),
        provider=payload.provider,
        model=payload.model.strip(),
        endpoint_url=safe_url,
        api_key_encrypted=encrypt_api_key(payload.api_key),
        key_prefix=key_prefix(payload.api_key),
        created_by=user.id,
    )
    db.add(p)
    db.commit()
    return {
        "id": p.id,
        "name": p.name,
        "provider": p.provider,
        "model": p.model,
        "endpoint_url": p.endpoint_url,
        "key_prefix": p.key_prefix,
    }


@router.delete("/ai-providers/{provider_id}")
def delete_ai_provider(
    provider_id: str,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    p = db.query(AIProvider).filter(AIProvider.id == provider_id, AIProvider.tenant_id == user.tenant_id).first()
    if not p:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI provider not found")
    db.delete(p)
    db.commit()
    return {"deleted": True, "id": provider_id}


def _resolve_accessible_dataset(db: Session, tenant_id: str, dataset_id: str) -> Dataset:
    ds = (
        db.query(Dataset)
        .filter(
            Dataset.id == dataset_id,
            or_(Dataset.tenant_id == tenant_id, Dataset.is_default == 1),
        )
        .first()
    )
    if not ds:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
    return ds


@router.post("/jobs/estimate")
def estimate_job(
    payload: JobEstimateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = _resolve_accessible_dataset(db, user.tenant_id, payload.dataset_id)
    providers = (
        db.query(AIProvider)
        .filter(AIProvider.tenant_id == user.tenant_id, AIProvider.id.in_(payload.provider_ids))
        .all()
    )
    if len(providers) != len(set(payload.provider_ids)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="One or more AI providers not found")

    estimated = ds.case_count * len(providers)
    return {
        "dataset_id": ds.id,
        "dataset_name": ds.name,
        "case_count": ds.case_count,
        "provider_count": len(providers),
        "estimated_calls": estimated,
        "within_limit": estimated <= settings.max_calls_per_job,
    }


@router.post("/jobs", status_code=status.HTTP_201_CREATED)
def create_job(
    payload: JobEstimateRequest,
    user: User = Depends(require_role("admin", "analyst")),
    db: Session = Depends(get_db),
):
    ds = _resolve_accessible_dataset(db, user.tenant_id, payload.dataset_id)
    providers = (
        db.query(AIProvider)
        .filter(AIProvider.tenant_id == user.tenant_id, AIProvider.id.in_(payload.provider_ids))
        .all()
    )
    if len(providers) != len(set(payload.provider_ids)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="One or more AI providers not found")

    estimated = ds.case_count * len(providers)
    if estimated > settings.max_calls_per_job:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Estimated calls ({estimated}) exceed per-job limit ({settings.max_calls_per_job})",
        )

    now = _utcnow()
    job = TestJob(
        tenant_id=user.tenant_id,
        dataset_id=ds.id,
        provider_ids_json=json.dumps([p.id for p in providers]),
        status="queued",
        estimated_calls=estimated,
        total_calls=estimated,
        completed_calls=0,
        failed_calls=0,
        created_by=user.id,
        created_at=now,
        updated_at=now,
    )
    db.add(job)
    db.commit()
    return {
        "id": job.id,
        "status": job.status,
        "dataset_id": job.dataset_id,
        "estimated_calls": job.estimated_calls,
    }


@router.get("/jobs")
def list_jobs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(TestJob)
        .filter(TestJob.tenant_id == user.tenant_id)
        .order_by(TestJob.created_at.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": j.id,
                "dataset_id": j.dataset_id,
                "provider_ids": json.loads(j.provider_ids_json),
                "status": j.status,
                "total_calls": j.total_calls,
                "completed_calls": j.completed_calls,
                "failed_calls": j.failed_calls,
                "error_message": j.error_message,
                "created_at": j.created_at.isoformat(),
            }
            for j in rows
        ]
    }


@router.get("/compare")
def compare_agents(
    dataset_id: str = Query(...),
    agent_a: str = Query(...),
    agent_b: str = Query(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows_a = (
        db.query(AgentRun, AuditCase)
        .join(AuditCase, AgentRun.case_id == AuditCase.case_id)
        .filter(
            AgentRun.tenant_id == user.tenant_id,
            AuditCase.dataset_id == dataset_id,
            AgentRun.agent_id == agent_a,
        )
        .all()
    )
    rows_b = (
        db.query(AgentRun, AuditCase)
        .join(AuditCase, AgentRun.case_id == AuditCase.case_id)
        .filter(
            AgentRun.tenant_id == user.tenant_id,
            AuditCase.dataset_id == dataset_id,
            AgentRun.agent_id == agent_b,
        )
        .all()
    )
    map_a = {c.case_id: (r, c) for r, c in rows_a}
    map_b = {c.case_id: (r, c) for r, c in rows_b}
    shared_ids = sorted(set(map_a.keys()) & set(map_b.keys()))

    summary_a = compute_metrics([map_a[cid][0].outcome_class for cid in shared_ids])
    summary_b = compute_metrics([map_b[cid][0].outcome_class for cid in shared_ids])

    disagreements = []
    for cid in shared_ids:
        ra, case = map_a[cid]
        rb, _ = map_b[cid]
        if ra.predicted_label != rb.predicted_label:
            disagreements.append(
                {
                    "case_id": cid,
                    "title": case.title,
                    "gold_label": case.gold_label,
                    "agent_a_prediction": ra.predicted_label,
                    "agent_a_outcome": ra.outcome_class,
                    "agent_b_prediction": rb.predicted_label,
                    "agent_b_outcome": rb.outcome_class,
                }
            )

    def _ser(s):
        return {
            "tp": s.tp,
            "fp": s.fp,
            "tn": s.tn,
            "fn": s.fn,
            "unscored": s.unscored,
            "n_scored": s.n_scored,
            "n_total": s.n_total,
            "recall": s.recall,
            "precision": s.precision,
            "accuracy": s.accuracy,
        }

    return {
        "dataset_id": dataset_id,
        "shared_cases": len(shared_ids),
        "agent_a": {"id": agent_a, "metrics": _ser(summary_a)},
        "agent_b": {"id": agent_b, "metrics": _ser(summary_b)},
        "disagreements": disagreements,
    }
