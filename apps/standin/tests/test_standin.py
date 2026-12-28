"""Tests for the stand-in fixture agent."""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from apps.standin.standin import (  # noqa: E402
    build_deepseek_request_messages,
    build_deepseek_run_payload,
    build_run_payload,
)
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


def test_deepseek_keeps_untrusted_alert_out_of_system_prompt() -> None:
    cases = json.loads(FIXTURE_CASES.read_text(encoding="utf-8"))
    xss_case = cases[1]  # Contains SQLi/XSS text
    msgs = build_deepseek_request_messages(xss_case)
    assert msgs[0]["role"] == "system"
    assert msgs[1]["role"] == "user"
    assert "<script>" not in msgs[0]["content"]
    assert xss_case["case_id"] in msgs[1]["content"]


def test_deepseek_payload_parses_json_and_handles_timeout() -> None:
    import httpx

    cases = json.loads(FIXTURE_CASES.read_text(encoding="utf-8"))
    case = cases[0]

    def ok_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "predicted_label": "attack",
                                    "confidence": 0.91,
                                    "steps": [
                                        {"seq": 1, "type": "inspect", "name": "flag_check", "detail": "High SYN burst"}
                                    ],
                                    "evidence": [
                                        {"claim": "42 failed SSH attempts", "source_ref": "input.body"}
                                    ],
                                }
                            )
                        }
                    }
                ]
            },
        )

    ok_client = httpx.Client(transport=httpx.MockTransport(ok_handler))
    ok_payload = build_deepseek_run_payload(case, "sk-test", http_client=ok_client)
    validated = RunIngestRequest(**ok_payload)
    assert validated.agent_id == "deepseek"
    assert validated.status == "ok"
    assert validated.predicted_label == "attack"
    assert validated.confidence == 0.91

    def timeout_handler(_req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    to_client = httpx.Client(transport=httpx.MockTransport(timeout_handler))
    to_payload = build_deepseek_run_payload(case, "sk-test", http_client=to_client)
    validated_to = RunIngestRequest(**to_payload)
    assert validated_to.status == "timeout"
    assert validated_to.predicted_label == "unknown"
