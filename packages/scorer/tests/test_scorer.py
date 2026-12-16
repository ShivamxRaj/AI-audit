"""Exhaustive unit tests for packages.scorer and fixture-20 hand-count verification."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from packages.scorer import classify_run, compute_metrics  # noqa: E402

FIXTURE_CASES = REPO_ROOT / "ops" / "seed" / "fixture-20.json"
FIXTURE_RUNS = REPO_ROOT / "ops" / "seed" / "fixture-20-expected-runs.json"


@pytest.mark.parametrize(
    ("gold", "pred", "status", "expected"),
    [
        # Valid scored cases
        ("attack", "attack", "ok", "TP"),
        ("benign", "attack", "ok", "FP"),
        ("benign", "benign", "ok", "TN"),
        ("attack", "benign", "ok", "FN"),
        # Unknown prediction -> unscored
        ("attack", "unknown", "ok", "unscored"),
        ("benign", "unknown", "ok", "unscored"),
        # Non-ok status -> unscored (never dropped, never stuffed into TN)
        ("attack", "attack", "error", "unscored"),
        ("benign", "benign", "error", "unscored"),
        ("attack", "benign", "timeout", "unscored"),
        ("benign", "attack", "timeout", "unscored"),
        ("attack", "unknown", "error", "unscored"),
        ("benign", "unknown", "timeout", "unscored"),
        # Missing or invalid gold_label -> unscored
        (None, "attack", "ok", "unscored"),
        (None, "benign", "ok", "unscored"),
        ("", "benign", "ok", "unscored"),
        ("invalid", "attack", "ok", "unscored"),
        # Missing or invalid pred/status -> unscored
        ("attack", None, "ok", "unscored"),
        ("attack", "attack", None, "unscored"),
    ],
)
def test_classify_run_exhaustive(
    gold: str | None,
    pred: str | None,
    status: str | None,
    expected: str,
) -> None:
    assert classify_run(gold, pred, status) == expected


def test_compute_metrics_zero_denominators() -> None:
    empty = compute_metrics([])
    assert empty.n_total == 0
    assert empty.n_scored == 0
    assert empty.precision is None
    assert empty.recall is None
    assert empty.fnr is None
    assert empty.accuracy is None
    assert empty.unscored_rate is None

    only_tn = compute_metrics(["TN", "TN", "unscored"])
    assert only_tn.tp == 0
    assert only_tn.fp == 0
    assert only_tn.tn == 2
    assert only_tn.fn == 0
    assert only_tn.unscored == 1
    assert only_tn.n_scored == 2
    assert only_tn.n_total == 3
    assert only_tn.precision is None  # TP + FP == 0 -> n/a
    assert only_tn.recall is None  # TP + FN == 0 -> n/a
    assert only_tn.fnr is None  # TP + FN == 0 -> n/a
    assert only_tn.accuracy == 1.0
    assert only_tn.unscored_rate == pytest.approx(1 / 3)


def test_compute_metrics_rejects_unknown_class() -> None:
    with pytest.raises(ValueError, match="Unknown outcome class"):
        compute_metrics(["TP", "BOGUS"])  # type: ignore[list-item]


def test_fixture_20_hand_count_matches_scorer() -> None:
    cases = {c["case_id"]: c for c in json.loads(FIXTURE_CASES.read_text(encoding="utf-8"))}
    runs = json.loads(FIXTURE_RUNS.read_text(encoding="utf-8"))

    assert len(cases) == 20
    assert len(runs) == 20

    outcomes = []
    for run in runs:
        case = cases[run["case_id"]]
        actual = classify_run(case["gold_label"], run["predicted_label"], run["status"])
        assert actual == run["expected_outcome"], f"Mismatch on {run['case_id']}"
        outcomes.append(actual)

    summary = compute_metrics(outcomes)
    assert summary.tp == 7
    assert summary.fp == 1
    assert summary.tn == 7
    assert summary.fn == 2
    assert summary.unscored == 3
    assert summary.n_scored == 17
    assert summary.n_total == 20
    assert summary.precision == pytest.approx(7 / 8)
    assert summary.recall == pytest.approx(7 / 9)
    assert summary.fnr == pytest.approx(2 / 9)
    assert summary.accuracy == pytest.approx(14 / 17)
    assert summary.unscored_rate == pytest.approx(3 / 20)
