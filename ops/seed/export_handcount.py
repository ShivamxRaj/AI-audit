"""Export fixture-20 cases and expected runs to a spreadsheet-ready CSV for hand-count verification."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from packages.scorer import classify_run  # noqa: E402


def export_handcount_csv(cases_path: Path, runs_path: Path, out_csv: Path) -> int:
    cases = {c["case_id"]: c for c in json.loads(cases_path.read_text(encoding="utf-8"))}
    runs = json.loads(runs_path.read_text(encoding="utf-8"))

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["case_id", "title", "gold_label", "predicted_label", "status", "outcome_class"])
        for run in runs:
            case = cases[run["case_id"]]
            outcome = classify_run(case["gold_label"], run["predicted_label"], run["status"])
            writer.writerow([
                case["case_id"],
                case["input"]["title"],
                case["gold_label"],
                run["predicted_label"],
                run["status"],
                outcome,
            ])
    return len(runs)


def main() -> int:
    parser = argparse.ArgumentParser(description="Export 20-case hand-count CSV.")
    parser.add_argument("--cases", type=Path, default=REPO_ROOT / "ops" / "seed" / "fixture-20.json")
    parser.add_argument("--runs", type=Path, default=REPO_ROOT / "ops" / "seed" / "fixture-20-expected-runs.json")
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "ops" / "seed" / "fixture-20-handcount.csv")
    args = parser.parse_args()

    count = export_handcount_csv(args.cases, args.runs, args.out)
    print(f"Exported {count} rows to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
