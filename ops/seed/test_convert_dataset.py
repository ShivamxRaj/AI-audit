"""Unit tests for ops/seed/convert_dataset.py."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ops.seed.convert_dataset import convert_csv_to_cases  # noqa: E402


def test_convert_csv_stratified_sample(tmp_path: Path) -> None:
    csv_path = tmp_path / "sample_ids.csv"
    out_path = tmp_path / "cases.json"

    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            " Destination Port", "Flow Duration", "Total Fwd Packets", "Total Backward Packets",
            "Flow Bytes/s", "SYN Flag Count", "ACK Flag Count", "RST Flag Count", " Label",
        ])
        for i in range(60):
            writer.writerow([22, 1200 + i, 10, 8, 5000, 1, 0, 1, "FTP-Patator"])
        for i in range(60):
            writer.writerow([443, 800 + i, 4, 4, 1200, 1, 1, 0, "BENIGN"])

    stats = convert_csv_to_cases(csv_path, out_path, attack_count=50, benign_count=50, seed=42)
    assert stats == {"total": 100, "attack": 50, "benign": 50}

    cases = json.loads(out_path.read_text(encoding="utf-8"))
    assert len(cases) == 100
    assert sum(1 for c in cases if c["gold_label"] == "attack") == 50
    assert sum(1 for c in cases if c["gold_label"] == "benign") == 50
    assert all(c["schema_version"] == 1 for c in cases)
    assert all("TCP Flags: SYN=" in c["input"]["body"] for c in cases)


def test_convert_csv_rejects_attack_only_dataset(tmp_path: Path) -> None:
    csv_path = tmp_path / "attack_only.csv"
    out_path = tmp_path / "cases.json"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Destination Port", "Label"])
        for _ in range(60):
            writer.writerow([22, "SSH-Patator"])

    with pytest.raises(ValueError, match="Insufficient rows"):
        convert_csv_to_cases(csv_path, out_path, attack_count=50, benign_count=50)
