"""Background worker that processes queued TestJob records from the DB (Requirements §4).

Uses the unified OpenAI-compatible chat completions adapter (works with DeepSeek,
OpenAI, Groq, OpenRouter, or any SSRF-validated custom HTTPS endpoint).
Never sends gold_label to the AI provider.
"""
from __future__ import annotations

import json
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from apps.standin.standin import build_deepseek_run_payload  # noqa: E402
from packages.scorer import classify_run  # noqa: E402

from .crypto import decrypt_api_key  # noqa: E402
from .db import SessionLocal  # noqa: E402
from .main import _recompute_snapshot  # noqa: E402
from .models import AIProvider, AgentRun, AuditCase, TestJob  # noqa: E402
from .ssrf import validate_external_https_url  # noqa: E402


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def process_one_job(db: Session, http_client=None, max_retries: int = 1, resolve_dns: bool = True) -> bool:
    """Claim and process a single queued TestJob. Returns True if a job was processed."""
    job = (
        db.query(TestJob)
        .filter(TestJob.status == "queued")
        .order_by(TestJob.created_at.asc())
        .first()
    )
    if job is None:
        return False

    job.status = "running"
    job.updated_at = _utcnow()
    db.commit()

    try:
        provider_ids = json.loads(job.provider_ids_json)
        providers = (
            db.query(AIProvider)
            .filter(AIProvider.tenant_id == job.tenant_id, AIProvider.id.in_(provider_ids))
            .all()
        )
        cases = (
            db.query(AuditCase)
            .filter(AuditCase.dataset_id == job.dataset_id)
            .order_by(AuditCase.case_id.asc())
            .all()
        )
        if not providers or not cases:
            job.status = "failed"
            job.error_message = "Missing providers or dataset cases"
            job.updated_at = _utcnow()
            db.commit()
            return True

        job.total_calls = len(providers) * len(cases)
        job.completed_calls = 0
        job.failed_calls = 0
        db.commit()

        for provider in providers:
            try:
                safe_url = validate_external_https_url(provider.endpoint_url, resolve_dns=resolve_dns)
                raw_api_key = decrypt_api_key(provider.api_key_encrypted)
            except ValueError as exc:
                job.failed_calls += len(cases)
                job.error_message = str(exc)
                job.updated_at = _utcnow()
                db.commit()
                continue

            base_url = safe_url.rstrip("/")
            if base_url.endswith("/chat/completions"):
                base_url = base_url[: -len("/chat/completions")]

            dataset_version = cases[0].dataset_version
            agent_id = provider.name

            for case in cases:
                case_dict = {
                    "case_id": case.case_id,
                    "input": {
                        "channel": case.channel,
                        "title": case.title,
                        "body": case.body,
                    },
                    # NOTE: gold_label is intentionally NOT included here.
                }
                payload = None
                for _attempt in range(max_retries + 1):
                    payload = build_deepseek_run_payload(
                        case=case_dict,
                        deepseek_api_key=raw_api_key,
                        agent_id=agent_id,
                        model=provider.model,
                        base_url=base_url,
                        http_client=http_client,
                    )
                    if payload["status"] == "ok":
                        break

                assert payload is not None
                outcome = classify_run(case.gold_label, payload["predicted_label"], payload["status"])
                # Scope run_id to tenant_id so two enterprises using the same agent name/model
                # on the shared default benchmark never collide or silently drop runs.
                run_id = str(
                    uuid.uuid5(
                        uuid.NAMESPACE_URL,
                        f"{job.tenant_id}:{agent_id}:{provider.model}:{case.case_id}",
                    )
                )
                if db.get(AgentRun, run_id) is None:
                    db.add(
                        AgentRun(
                            run_id=run_id,
                            tenant_id=job.tenant_id,
                            agent_id=agent_id,
                            agent_version=provider.model,
                            case_id=case.case_id,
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
                if payload["status"] == "ok":
                    job.completed_calls += 1
                else:
                    job.failed_calls += 1
                job.updated_at = _utcnow()
                db.commit()

            _recompute_snapshot(db, agent_id, provider.model, job.dataset_id, dataset_version, tenant_id=job.tenant_id)
            db.commit()

        job.status = "completed"
        job.updated_at = _utcnow()
        db.commit()
    except Exception as exc:
        job.status = "failed"
        job.error_message = f"Worker error: {type(exc).__name__}"
        job.updated_at = _utcnow()
        db.commit()

    return True


def main() -> int:
    print("Audit background worker started. Polling test_jobs...")
    while True:
        with SessionLocal() as db:
            processed = process_one_job(db)
        if not processed:
            time.sleep(3)


if __name__ == "__main__":
    raise SystemExit(main())
