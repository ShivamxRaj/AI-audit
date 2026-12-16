"""Tests for the stand-in fixture agent."""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from apps.standin.standin import build_run_payload  # noqa: E402
from apps.api.app.schemas import RunIngestRequest  # noqa: E402

FIXTURE_CASES = REPO_ROOT / "ops" / "seed" / "fixture-20.json"


def test_standin_generates_valid_schema_and_injects_missed_attacks() -> None:
    cases = json.loads(FIXTURE_CASES.read_text(encoding="utf-8"))
    rng = random.Random(42)

    fn_count = 0
    for idx, case in enumerate(cases):
        payload = build_run_payload(
            case=case,
            agent_id="standin",
            agent_version="0.1.0",
            rng=rng,
            fn_rate=0.30,
            fp_rate=0.10,
            unscored_rate=0.05,
            offset_seconds=idx,
        )
        # Must validate against FastAPI / schema_version=1 contract
        validated = RunIngestRequest(**payload)
        assert validated.schema_version == 1
        assert len(validated.steps) >= 1
        if case["gold_label"] == "attack" and validated.status == "ok" and validated.predicted_label == "benign":
            fn_count += 1

    assert fn_count >= 1
