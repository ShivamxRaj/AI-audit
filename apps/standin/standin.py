"""Stand-in test agent for AI Agent Audit & Accuracy Dashboard (v1).

Reads labelled cases from a local JSON fixture and posts realistic runs to
POST /api/v1/runs. Does NOT call an LLM or access any live corporate systems.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path


def simulate_verdict(
    gold_label: str,
    rng: random.Random,
    fn_rate: float,
    fp_rate: float,
    unscored_rate: float,
) -> tuple[str, str, float]:
    """Return (status, predicted_label, confidence) for a given gold_label."""
    roll = rng.random()
    if roll < unscored_rate:
        choice = rng.choice(["error", "timeout", "unknown"])
        if choice == "unknown":
            return "ok", "unknown", round(rng.uniform(0.10, 0.35), 2)
        return choice, "unknown", 0.0

    if gold_label == "attack":
        if rng.random() < fn_rate:
            return "ok", "benign", round(rng.uniform(0.51, 0.72), 2)
        return "ok", "attack", round(rng.uniform(0.75, 0.98), 2)

    # gold_label == "benign"
    if rng.random() < fp_rate:
        return "ok", "attack", round(rng.uniform(0.52, 0.74), 2)
    return "ok", "benign", round(rng.uniform(0.80, 0.99), 2)


def build_run_payload(
    case: dict,
    agent_id: str,
    agent_version: str,
    rng: random.Random,
    fn_rate: float,
    fp_rate: float,
    unscored_rate: float,
    offset_seconds: int,
) -> dict:
    """Construct a schema_version=1 RunIngest JSON payload."""
    status, predicted_label, confidence = simulate_verdict(
        case["gold_label"],
        rng=rng,
        fn_rate=fn_rate,
        fp_rate=fp_rate,
        unscored_rate=unscored_rate,
    )
    started = datetime(2026, 12, 18, 10, 0, 0, tzinfo=timezone.utc) + timedelta(seconds=offset_seconds * 5)
    ended = started + timedelta(seconds=rng.randint(2, 6))
    run_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{agent_id}:{agent_version}:{case['case_id']}"))

    return {
        "schema_version": 1,
        "run_id": run_id,
        "agent_id": agent_id,
        "agent_version": agent_version,
        "case_id": case["case_id"],
        "started_at": started.isoformat().replace("+00:00", "Z"),
        "ended_at": ended.isoformat().replace("+00:00", "Z"),
        "status": status,
        "predicted_label": predicted_label,
        "confidence": confidence,
        "steps": [
            {
                "seq": 1,
                "type": "retrieve",
                "name": "lookup_case",
                "detail": f"fetched {case['case_id']} ({case['input']['channel']})",
            },
            {
                "seq": 2,
                "type": "classify",
                "name": "heuristic_triage",
                "detail": f"scored title '{case['input']['title']}' -> {predicted_label} ({status})",
            },
        ],
        "evidence": [
            {
                "claim": f"stand-in heuristic evaluated {case['case_id']}",
                "source_ref": "input.body",
            }
        ],
    }


def run_standin(
    cases_path: Path,
    api_url: str,
    agent_key: str,
    agent_id: str = "standin",
    agent_version: str = "0.1.0",
    fn_rate: float = 0.15,
    fp_rate: float = 0.05,
    unscored_rate: float = 0.05,
    seed: int = 42,
) -> dict[str, int]:
    """Post simulated runs for all cases in cases_path to POST /api/v1/runs."""
    import httpx

    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    rng = random.Random(seed)
    counts = {"posted": 0, "TP": 0, "FP": 0, "TN": 0, "FN": 0, "unscored": 0}

    with httpx.Client(base_url=api_url, timeout=10.0) as client:
        for idx, case in enumerate(cases):
            payload = build_run_payload(
                case=case,
                agent_id=agent_id,
                agent_version=agent_version,
                rng=rng,
                fn_rate=fn_rate,
                fp_rate=fp_rate,
                unscored_rate=unscored_rate,
                offset_seconds=idx,
            )
            res = client.post(
                "/api/v1/runs",
                json=payload,
                headers={"Authorization": f"Bearer {agent_key}"},
            )
            res.raise_for_status()
            outcome = res.json()["outcome_class"]
            counts["posted"] += 1
            counts[outcome] = counts.get(outcome, 0) + 1

    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description="Run stand-in fixture agent against Audit API.")
    parser.add_argument("--cases", type=Path, default=Path("ops/seed/fixture-20.json"))
    parser.add_argument("--api-url", default=os.getenv("AUDIT_API_URL", "http://localhost:8000"))
    parser.add_argument("--agent-key", default=os.getenv("AUDIT_AGENT_KEY", ""))
    parser.add_argument("--agent-id", default="standin")
    parser.add_argument("--agent-version", default="0.1.0")
    parser.add_argument("--fn-rate", type=float, default=0.15)
    parser.add_argument("--fp-rate", type=float, default=0.05)
    parser.add_argument("--unscored-rate", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    if not args.agent_key:
        raise SystemExit("Error: --agent-key or AUDIT_AGENT_KEY is required")

    summary = run_standin(
        cases_path=args.cases,
        api_url=args.api_url,
        agent_key=args.agent_key,
        agent_id=args.agent_id,
        agent_version=args.agent_version,
        fn_rate=args.fn_rate,
        fp_rate=args.fp_rate,
        unscored_rate=args.unscored_rate,
        seed=args.seed,
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
