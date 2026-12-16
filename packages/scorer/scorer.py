"""Pure scoring engine for AI Agent Audit & Accuracy Dashboard (v1).

No network calls, no database access, no side effects.
Same (gold_label, predicted_label, status) always yields the same outcome class.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

GoldLabel = Literal["attack", "benign"]
PredictedLabel = Literal["attack", "benign", "unknown"]
RunStatus = Literal["ok", "error", "timeout"]
OutcomeClass = Literal["TP", "FP", "TN", "FN", "unscored"]

_VALID_GOLD = frozenset({"attack", "benign"})
_VALID_PRED = frozenset({"attack", "benign", "unknown"})
_VALID_STATUS = frozenset({"ok", "error", "timeout"})

_OUTCOME_MATRIX: dict[tuple[str, str], OutcomeClass] = {
    ("attack", "attack"): "TP",
    ("benign", "attack"): "FP",
    ("benign", "benign"): "TN",
    ("attack", "benign"): "FN",
}


@dataclass(frozen=True)
class ScoreSummary:
    """Exact counts and derived rates for a collection of run outcomes."""

    tp: int
    fp: int
    tn: int
    fn: int
    unscored: int
    n_scored: int
    n_total: int
    precision: float | None
    recall: float | None
    fnr: float | None
    accuracy: float | None
    unscored_rate: float | None


def classify_run(
    gold_label: str | None,
    predicted_label: str | None,
    status: str | None,
) -> OutcomeClass:
    """Classify a single agent run into TP, FP, TN, FN, or unscored.

    Rules (Roadmap Section 5.2):
    - If status != "ok", or predicted_label == "unknown", or gold_label is missing/invalid,
      the run is "unscored" (never dropped, never stuffed into TN).
    - Otherwise, map (gold_label, predicted_label) via the confusion matrix.
    """
    if status not in _VALID_STATUS or status != "ok":
        return "unscored"
    if predicted_label not in _VALID_PRED or predicted_label == "unknown":
        return "unscored"
    if gold_label not in _VALID_GOLD:
        return "unscored"
    return _OUTCOME_MATRIX[(gold_label, predicted_label)]


def _safe_div(numerator: int, denominator: int) -> float | None:
    """Return numerator / denominator, or None when denominator is zero."""
    if denominator == 0:
        return None
    return numerator / denominator


def compute_metrics(outcomes: Iterable[OutcomeClass]) -> ScoreSummary:
    """Compute counts and classification metrics from an iterable of outcome classes."""
    counts = {"TP": 0, "FP": 0, "TN": 0, "FN": 0, "unscored": 0}
    for outcome in outcomes:
        if outcome not in counts:
            raise ValueError(f"Unknown outcome class: {outcome!r}")
        counts[outcome] += 1

    tp = counts["TP"]
    fp = counts["FP"]
    tn = counts["TN"]
    fn = counts["FN"]
    unscored = counts["unscored"]

    n_scored = tp + fp + tn + fn
    n_total = n_scored + unscored

    return ScoreSummary(
        tp=tp,
        fp=fp,
        tn=tn,
        fn=fn,
        unscored=unscored,
        n_scored=n_scored,
        n_total=n_total,
        precision=_safe_div(tp, tp + fp),
        recall=_safe_div(tp, tp + fn),
        fnr=_safe_div(fn, tp + fn),
        accuracy=_safe_div(tp + tn, n_scored),
        unscored_rate=_safe_div(unscored, n_total),
    )
