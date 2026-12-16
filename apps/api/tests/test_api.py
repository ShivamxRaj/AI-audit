"""API, RBAC, contract, and security tests for apps.api."""
from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path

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
from apps.api.app.models import User  # noqa: E402
from apps.api.app.security import hash_password  # noqa: E402
from apps.api.app.seed import seed_cases_from_file  # noqa: E402

FIXTURE_CASES = REPO_ROOT / "ops" / "seed" / "fixture-20.json"
FIXTURE_RUNS = REPO_ROOT / "ops" / "seed" / "fixture-20-expected-runs.json"


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)

    with TestingSession() as db:
        seed_cases_from_file(db, FIXTURE_CASES)
        db.add_all(
            [
                User(
                    email="admin@company.local",
                    name="Admin User",
                    role="admin",
                    password_hash=hash_password("AdminPass123!"),
                ),
                User(
                    email="analyst@company.local",
                    name="Analyst User",
                    role="analyst",
                    password_hash=hash_password("AnalystPass123!"),
                ),
                User(
                    email="manager@company.local",
                    name="Manager User",
                    role="manager",
                    password_hash=hash_password("ManagerPass123!"),
                ),
            ]
        )
        db.commit()

    def _override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _login(client: TestClient, email: str, password: str) -> None:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text


def test_health_and_ready(client: TestClient) -> None:
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/ready").json() == {"status": "ready"}


def test_rbac_matrix(client: TestClient) -> None:
    # Logged-out visitor cannot read runs or metrics
    assert client.get("/api/v1/runs").status_code == 401
    assert client.get("/api/v1/metrics").status_code == 401

    # Analyst can read runs/metrics, CANNOT create users or agent keys
    _login(client, "analyst@company.local", "AnalystPass123!")
    assert client.get("/api/v1/me").json()["role"] == "analyst"
    assert client.get("/api/v1/runs").status_code == 200
    assert (
        client.post(
            "/api/v1/admin/users",
            json={"email": "x@y.com", "name": "X", "role": "analyst", "password": "Password123!"},
        ).status_code
        == 403
    )
    assert client.post("/api/v1/admin/agent-keys", json={"name": "k1"}).status_code == 403

    # Admin can create, list, and revoke agent keys
    _login(client, "admin@company.local", "AdminPass123!")
    key_res = client.post("/api/v1/admin/agent-keys", json={"name": "standin-dev"})
    assert key_res.status_code == 201
    key_data = key_res.json()
    assert key_data["key"].startswith("agk_")

    listed = client.get("/api/v1/admin/agent-keys")
    assert listed.status_code == 200
    assert any(k["id"] == key_data["id"] and "key" not in k for k in listed.json()["items"])

    revoked = client.post(f"/api/v1/admin/agent-keys/{key_data['id']}/revoke")
    assert revoked.status_code == 200
    assert revoked.json()["revoked"] is True


def test_ingest_idempotency_html_strip_and_metrics_consistency(client: TestClient) -> None:
    _login(client, "admin@company.local", "AdminPass123!")
    raw_key = client.post("/api/v1/admin/agent-keys", json={"name": "standin"}).json()["key"]
    key_id = client.post("/api/v1/admin/agent-keys", json={"name": "temp"}).json()["id"]
    client.post(f"/api/v1/admin/agent-keys/{key_id}/revoke")

    # Unauthenticated ingest fails
    assert client.post("/api/v1/runs", json={}).status_code == 401

    runs = json.loads(FIXTURE_RUNS.read_text(encoding="utf-8"))
    headers = {"Authorization": f"Bearer {raw_key}"}

    for idx, r in enumerate(runs):
        run_id = f"00000000-0000-0000-0000-{idx + 1:012d}"
        payload = {
            "schema_version": 1,
            "run_id": run_id,
            "agent_id": "standin",
            "agent_version": "0.1.0",
            "case_id": r["case_id"],
            "started_at": f"2026-12-18T10:00:{idx:02d}Z",
            "ended_at": f"2026-12-18T10:00:{idx:02d}Z",
            "status": r["status"],
            "predicted_label": r["predicted_label"],
            "confidence": 0.75,
            "steps": [
                {
                    "seq": 1,
                    "type": "retrieve",
                    "name": "lookup_case",
                    "detail": f"checked <b>{r['case_id']}</b><script>bad()</script>",
                }
            ],
            "evidence": [{"claim": "fixture step", "source_ref": "input.body"}],
        }
        res = client.post("/api/v1/runs", json=payload, headers=headers)
        assert res.status_code == 201, res.text
        assert res.json()["outcome_class"] == r["expected_outcome"]

        # Duplicate run_id is idempotent
        dup = client.post("/api/v1/runs", json=payload, headers=headers)
        assert dup.status_code == 200
        assert dup.json()["idempotent"] is True

    # Verify metrics snapshot matches fixture-20 hand count
    _login(client, "analyst@company.local", "AnalystPass123!")
    metrics = client.get("/api/v1/metrics").json()
    assert metrics["tp"] == 7
    assert metrics["fp"] == 1
    assert metrics["tn"] == 7
    assert metrics["fn"] == 2
    assert metrics["unscored"] == 3
    assert metrics["n_scored"] == 17
    assert metrics["n_total"] == 20
    assert metrics["recall"] == pytest.approx(7 / 9)
    assert metrics["precision"] == pytest.approx(7 / 8)

    # Missed-attacks count must equal metrics FN count
    missed = client.get("/api/v1/missed-attacks").json()
    assert missed["total"] == metrics["fn"] == 2

    # Run detail strips HTML from input.body and step.detail
    detail = client.get("/api/v1/runs/00000000-0000-0000-0000-000000000002").json()
    assert "<script>" not in detail["input"]["body"]
    assert "<script>" not in detail["steps"][0]["detail"]
    assert "<b>" not in detail["steps"][0]["detail"]

    # Analyst feedback persists without altering gold_label
    fb_res = client.post(
        "/api/v1/runs/00000000-0000-0000-0000-000000000008/feedback",
        json={"verdict": "wrong", "comment": "Agent missed sudoers edit"},
    )
    assert fb_res.status_code == 201
    detail_after = client.get("/api/v1/runs/00000000-0000-0000-0000-000000000008").json()
    assert detail_after["gold_label"] == "attack"
    assert detail_after["feedback"][0]["verdict"] == "wrong"
    assert detail_after["feedback"][0]["user_name"] == "Analyst User"


def test_login_lockout(client: TestClient) -> None:
    for _ in range(5):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": "analyst@company.local", "password": "wrong-password"},
        )
        assert res.status_code == 401
    locked = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@company.local", "password": "AnalystPass123!"},
    )
    assert locked.status_code == 423
