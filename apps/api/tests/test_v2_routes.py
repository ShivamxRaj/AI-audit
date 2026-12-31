"""End-to-end tests for v2 multi-tenant signup, datasets, AI providers, SSRF, jobs, and cross-tenant isolation."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from apps.api.app.db import Base, get_db  # noqa: E402
from apps.api.app.main import app  # noqa: E402
from apps.api.app.models import AgentRun, ScoreSnapshot, TestJob  # noqa: E402
from apps.api.app.worker import process_one_job  # noqa: E402


@pytest.fixture()
def test_env():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)

    def _override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as c:
        yield c, TestingSession
    app.dependency_overrides.clear()


@pytest.fixture()
def client(test_env):
    c, _ = test_env
    return c


def _signup_and_login(client: TestClient, ent: str, email: str, password: str) -> dict:
    s = client.post(
        "/api/v1/auth/signup",
        json={"enterprise_name": ent, "name": f"{ent} Admin", "email": email, "password": password},
    )
    assert s.status_code == 201, s.text
    token = s.json()["verification_token_dev_only"]
    v = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert v.status_code == 200
    assert v.json()["verified"] is True

    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    return s.json()


def test_cross_tenant_isolation_datasets_providers_and_jobs(client: TestClient) -> None:
    # Enterprise A signs up, uploads a CSV dataset, adds an encrypted AI provider, queues a job
    _signup_and_login(client, "Alpha Corp", "alpha@corp.example", "AlphaPass123!")

    csv_data = (
        "case_id,title,body,gold_label\n"
        "a-1,SSH Brute,42 failed logins <b>root</b>,attack\n"
        "a-2,Normal HTTPS,TLS handshake ok,benign\n"
    ).encode("utf-8")
    up = client.post(
        "/api/v1/datasets/upload",
        data={"name": "Alpha Dataset"},
        files={"file": ("alpha.csv", io.BytesIO(csv_data), "text/csv")},
    )
    assert up.status_code == 201, up.text
    ds_id = up.json()["id"]
    assert up.json()["case_count"] == 2

    # SSRF block must reject internal/HTTP endpoint URLs
    bad = client.post(
        "/api/v1/ai-providers",
        json={
            "name": "Bad SSRF",
            "provider": "custom_https",
            "model": "evil",
            "endpoint_url": "http://127.0.0.1:8000/v1",
            "api_key": "sk-test-1234567890",
        },
    )
    assert bad.status_code == 400

    # Valid provider stores encrypted key and never echoes plaintext back
    raw_secret = "sk-alpha-super-secret-99999"
    prov = client.post(
        "/api/v1/ai-providers",
        json={
            "name": "Alpha DeepSeek",
            "provider": "deepseek",
            "model": "deepseek-chat",
            "endpoint_url": "https://api.deepseek.com/chat/completions",
            "api_key": raw_secret,
        },
    )
    assert prov.status_code == 201, prov.text
    prov_id = prov.json()["id"]
    assert raw_secret not in prov.text
    assert "api_key_encrypted" not in prov.text

    listed_p = client.get("/api/v1/ai-providers")
    assert len(listed_p.json()["items"]) == 1
    assert raw_secret not in listed_p.text

    # Estimate & queue job
    est = client.post("/api/v1/jobs/estimate", json={"dataset_id": ds_id, "provider_ids": [prov_id]})
    assert est.status_code == 200
    assert est.json()["estimated_calls"] == 2

    job = client.post("/api/v1/jobs", json={"dataset_id": ds_id, "provider_ids": [prov_id]})
    assert job.status_code == 201
    assert job.json()["status"] == "queued"

    # Switch to Enterprise B — must NOT see or delete Enterprise A's dataset, provider, or job!
    client.post("/api/v1/auth/logout")
    _signup_and_login(client, "Beta Corp", "beta@corp.example", "BetaPass123!")

    assert client.get("/api/v1/datasets").json()["items"] == []
    assert client.get("/api/v1/ai-providers").json()["items"] == []
    assert client.get("/api/v1/jobs").json()["items"] == []
    assert client.delete(f"/api/v1/datasets/{ds_id}").status_code == 404
    assert client.delete(f"/api/v1/ai-providers/{prov_id}").status_code == 404
    assert (
        client.post("/api/v1/jobs", json={"dataset_id": ds_id, "provider_ids": [prov_id]}).status_code
        == 404
    )


def test_worker_processes_job_without_sending_gold_label(test_env) -> None:
    client, session_factory = test_env
    _signup_and_login(client, "Gamma Corp", "gamma@corp.example", "GammaPass123!")

    csv_data = (
        "case_id,title,body,gold_label\n"
        "g-1,Port Scan,SYN flood detected on port 22,attack\n"
        "g-2,Health Check,GET /health 200 OK,benign\n"
    ).encode("utf-8")
    up = client.post(
        "/api/v1/datasets/upload",
        data={"name": "Gamma Dataset"},
        files={"file": ("gamma.csv", io.BytesIO(csv_data), "text/csv")},
    )
    assert up.status_code == 201, up.text
    ds_id = up.json()["id"]

    prov = client.post(
        "/api/v1/ai-providers",
        json={
            "name": "Gamma DeepSeek",
            "provider": "deepseek",
            "model": "deepseek-chat",
            "endpoint_url": "https://api.deepseek.com/chat/completions",
            "api_key": "sk-gamma-test-key-12345",
        },
    )
    assert prov.status_code == 201, prov.text
    prov_id = prov.json()["id"]

    job_resp = client.post("/api/v1/jobs", json={"dataset_id": ds_id, "provider_ids": [prov_id]})
    assert job_resp.status_code == 201, job_resp.text
    job_id = job_resp.json()["id"]

    captured_bodies: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body_text = request.content.decode("utf-8")
        captured_bodies.append(body_text)
        payload = json.loads(body_text)
        user_msg = " ".join(m["content"] for m in payload["messages"] if m["role"] == "user")
        pred = "attack" if "SYN flood" in user_msg else "benign"
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "predicted_label": pred,
                                    "confidence": 0.91,
                                    "steps": [{"type": "classify", "name": "triage", "detail": pred}],
                                    "evidence": [{"claim": f"classified as {pred}", "source_ref": "input.body"}],
                                }
                            )
                        }
                    }
                ]
            },
        )

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as mock_client:
        with session_factory() as db:
            processed = process_one_job(db, http_client=mock_client, max_retries=0, resolve_dns=False)
            assert processed is True

            job = db.get(TestJob, job_id)
            assert job is not None
            assert job.status == "completed"
            assert job.completed_calls == 2
            assert job.failed_calls == 0

            runs = db.query(AgentRun).filter(AgentRun.agent_id == "Gamma DeepSeek").all()
            assert len(runs) == 2

            snap = (
                db.query(ScoreSnapshot)
                .filter(ScoreSnapshot.agent_id == "Gamma DeepSeek", ScoreSnapshot.dataset_id == ds_id)
                .first()
            )
            assert snap is not None
            assert snap.tp == 1
            assert snap.tn == 1
            assert snap.fp == 0
            assert snap.fn == 0

    assert len(captured_bodies) == 2
    for body_text in captured_bodies:
        assert "gold_label" not in body_text


def test_unverified_user_blocked_and_resend_rate_limited(client: TestClient) -> None:
    s = client.post(
        "/api/v1/auth/signup",
        json={
            "enterprise_name": "Delta Corp",
            "name": "Delta Admin",
            "email": "delta@corp.example",
            "password": "DeltaPass123!",
        },
    )
    assert s.status_code == 201, s.text
    assert s.json()["expires_in_minutes"] == 30
    token = s.json()["verification_token_dev_only"]

    # Must refuse login BEFORE email is verified
    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "delta@corp.example", "password": "DeltaPass123!"},
    )
    assert blocked.status_code == 403

    # Must rate-limit resend within 60 seconds
    resend = client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "delta@corp.example"},
    )
    assert resend.status_code == 429

    # Verify email -> login now succeeds
    v = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert v.status_code == 200
    ok = client.post(
        "/api/v1/auth/login",
        json={"email": "delta@corp.example", "password": "DeltaPass123!"},
    )
    assert ok.status_code == 200


def test_new_enterprise_sees_zero_runs_and_scores_and_cannot_guess_run_id(test_env) -> None:
    client, session_factory = test_env
    # Seed a run under the default enterprise (simulates demo data)
    with session_factory() as db:
        db.add(
            AgentRun(
                run_id="demo-run-001",
                tenant_id="default-enterprise",
                agent_id="standin",
                agent_version="0.1.0",
                case_id=None,
                started_at="2026-12-30T10:00:00Z",
                ended_at="2026-12-30T10:00:01Z",
                status="ok",
                predicted_label="attack",
                confidence=0.9,
                outcome_class="TP",
                steps_json="[]",
                evidence_json="[]",
            )
        )
        db.commit()

    # Sign up a brand-new enterprise — must see ZERO runs/metrics and 404 on demo-run-001
    _signup_and_login(client, "Epsilon Corp", "epsilon@corp.example", "EpsilonPass123!")

    runs = client.get("/api/v1/runs")
    assert runs.status_code == 200
    assert runs.json()["total"] == 0
    assert runs.json()["items"] == []

    metrics = client.get("/api/v1/metrics")
    assert metrics.status_code == 200
    assert metrics.json()["n_total"] == 0

    missed = client.get("/api/v1/missed-attacks")
    assert missed.status_code == 200
    assert missed.json()["total"] == 0

    # Guessing another tenant's run_id MUST return 404
    assert client.get("/api/v1/runs/demo-run-001").status_code == 404
    assert (
        client.post(
            "/api/v1/runs/demo-run-001/feedback",
            json={"verdict": "wrong", "comment": "cross-tenant probe"},
        ).status_code
        == 404
    )


def test_cross_tenant_agent_keys_and_run_ingest_isolation(client: TestClient) -> None:
    _signup_and_login(client, "Zeta Corp", "zeta@corp.example", "ZetaPass123!")
    created = client.post("/api/v1/admin/agent-keys", json={"name": "zeta-key"})
    assert created.status_code == 201
    zeta_key_id = created.json()["id"]
    zeta_raw_key = created.json()["key"]

    ingest = client.post(
        "/api/v1/runs",
        headers={"Authorization": f"Bearer {zeta_raw_key}"},
        json={
            "schema_version": 1,
            "run_id": "zeta-run-001",
            "agent_id": "zeta-agent",
            "agent_version": "1.0",
            "case_id": None,
            "started_at": "2026-12-31T10:00:00Z",
            "ended_at": "2026-12-31T10:00:01Z",
            "status": "ok",
            "predicted_label": "attack",
            "confidence": 0.9,
            "steps": [],
            "evidence": [],
        },
    )
    assert ingest.status_code == 201

    # Switch to another enterprise — must NOT list/revoke Zeta's key or probe Zeta's run_id
    client.post("/api/v1/auth/logout")
    _signup_and_login(client, "Eta Corp", "eta@corp.example", "EtaPass123!")

    assert client.get("/api/v1/admin/agent-keys").json()["items"] == []
    assert client.post(f"/api/v1/admin/agent-keys/{zeta_key_id}/revoke").status_code == 404

    eta_key = client.post("/api/v1/admin/agent-keys", json={"name": "eta-key"}).json()["key"]
    collision = client.post(
        "/api/v1/runs",
        headers={"Authorization": f"Bearer {eta_key}"},
        json={
            "schema_version": 1,
            "run_id": "zeta-run-001",
            "agent_id": "eta-agent",
            "agent_version": "1.0",
            "case_id": None,
            "started_at": "2026-12-31T10:00:00Z",
            "ended_at": "2026-12-31T10:00:01Z",
            "status": "ok",
            "predicted_label": "benign",
            "confidence": 0.9,
            "steps": [],
            "evidence": [],
        },
    )
    assert collision.status_code == 409


def test_forgot_and_reset_password_flow(client: TestClient) -> None:
    _signup_and_login(client, "Theta Corp", "theta@corp.example", "OldPassword123!")
    client.post("/api/v1/auth/logout")

    # Unknown email must return neutral 200 (no account enumeration)
    unknown = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@corp.example"})
    assert unknown.status_code == 200
    assert unknown.json()["reset_token_dev_only"] is None

    # Valid email generates single-use token
    req = client.post("/api/v1/auth/forgot-password", json={"email": "theta@corp.example"})
    assert req.status_code == 200
    token = req.json()["reset_token_dev_only"]
    assert token

    # Cooldown enforces 429 within 60 seconds
    too_soon = client.post("/api/v1/auth/forgot-password", json={"email": "theta@corp.example"})
    assert too_soon.status_code == 429

    # Reset password succeeds
    reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "NewPassword456!"},
    )
    assert reset.status_code == 200
    assert reset.json()["reset"] is True

    # Reusing the same token MUST fail
    reused = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "AnotherPassword789!"},
    )
    assert reused.status_code == 400

    # Old password rejected, new password accepted
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "theta@corp.example", "password": "OldPassword123!"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "theta@corp.example", "password": "NewPassword456!"},
        ).status_code
        == 200
    )

