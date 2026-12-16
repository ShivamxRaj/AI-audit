"""Typed contract definitions matching packages/schema/*.schema.json (v1)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

GoldLabel = Literal["attack", "benign"]
PredictedLabel = Literal["attack", "benign", "unknown"]
RunStatus = Literal["ok", "error", "timeout"]
OutcomeClass = Literal["TP", "FP", "TN", "FN", "unscored"]


@dataclass(frozen=True)
class ScoreCounts:
    """Persisted counts and derived metrics for one (agent, version, dataset, version) snapshot."""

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
