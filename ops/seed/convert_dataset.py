"""Offline converter from labelled IDS CSV (e.g. CIC-IDS2017) to v1 AuditCase JSON.

Converts raw network flow rows into alert-shaped plain-text cases with TCP flags,
packet/byte rates, and a stratified sample (>=50 attack, >=50 benign by default).
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path


def _normalize_row(row: dict[str, str]) -> dict[str, str]:
    """Strip whitespace from CSV header names and string values."""
    return {k.strip(): (v.strip() if isinstance(v, str) else "") for k, v in row.items() if k}


def _classify_csv_label(raw_label: str) -> tuple[str, str | None]:
    """Map dataset label to (gold_label, attack_family)."""
    cleaned = raw_label.strip()
    if cleaned.upper() == "BENIGN":
        return "benign", None
    family = cleaned.lower().replace(" ", "_").replace("-", "_")
    return "attack", family


def row_to_case(
    row: dict[str, str],
    index: int,
    dataset_id: str,
    dataset_version: str,
    license_name: str,
) -> dict:
    """Convert one normalized CSV flow row into a schema_version=1 AuditCase dict."""
    norm = _normalize_row(row)
    raw_label = norm.get("Label") or norm.get("label")
    if not raw_label:
        raise ValueError(f"Row {index} missing Label column")

    gold_label, attack_family = _classify_csv_label(raw_label)
    src_ip = norm.get("Source IP") or norm.get("src_ip") or "198.51.100.10"
    dst_ip = norm.get("Destination IP") or norm.get("dst_ip") or "10.0.2.15"
    src_port = norm.get("Source Port") or norm.get("src_port") or "ephemeral"
    dst_port = norm.get("Destination Port") or norm.get("dst_port") or "unknown"
    proto = norm.get("Protocol") or norm.get("proto") or "TCP"
    flow_dur = norm.get("Flow Duration") or norm.get("dur") or "0"
    fwd_pkts = norm.get("Total Fwd Packets") or norm.get("spkts") or "0"
    bwd_pkts = norm.get("Total Backward Packets") or norm.get("dpkts") or "0"
    flow_bytes_s = norm.get("Flow Bytes/s") or "0"
    flow_pkts_s = norm.get("Flow Packets/s") or "0"
    avg_pkt = norm.get("Average Packet Size") or "0"
    init_win = norm.get("Init_Win_bytes_forward") or "0"

    syn = norm.get("SYN Flag Count") or "0"
    fin = norm.get("FIN Flag Count") or "0"
    rst = norm.get("RST Flag Count") or "0"
    psh = norm.get("PSH Flag Count") or "0"
    ack = norm.get("ACK Flag Count") or "0"
    urg = norm.get("URG Flag Count") or "0"

    title = f"Network flow {src_ip}:{src_port} -> {dst_ip}:{dst_port} ({proto})"
    body = (
        f"Source dataset: {dataset_id}\n"
        f"Endpoint: {src_ip}:{src_port} -> {dst_ip}:{dst_port} | Protocol: {proto}\n"
        f"TCP Flags: SYN={syn} ACK={ack} FIN={fin} RST={rst} PSH={psh} URG={urg}\n"
        f"Flow Stats: Duration(us)={flow_dur} | FwdPkts={fwd_pkts} | BwdPkts={bwd_pkts} | "
        f"FlowBytes/s={flow_bytes_s} | FlowPkts/s={flow_pkts_s} | AvgPktSize={avg_pkt} | InitWin={init_win}"
    )

    return {
        "schema_version": 1,
        "case_id": f"{dataset_id}-{index:06d}",
        "dataset_id": dataset_id,
        "dataset_version": dataset_version,
        "gold_label": gold_label,
        "attack_family": attack_family,
        "mitre_technique_id": None,
        "input": {
            "channel": "alert",
            "title": title,
            "body": body,
            "occurred_at": "2017-07-04T12:00:00Z",
        },
        "license": license_name,
    }


def convert_csv_to_cases(
    csv_path: Path,
    output_path: Path,
    dataset_id: str = "cic-ids2017-subset",
    dataset_version: str = "2026-12-16.1",
    license_name: str = "research-use-check-file",
    attack_count: int = 50,
    benign_count: int = 50,
    seed: int = 42,
) -> dict[str, int]:
    """Read csv_path, take a stratified sample, and write AuditCase JSON to output_path."""
    attacks: list[dict[str, str]] = []
    benigns: list[dict[str, str]] = []

    with csv_path.open("r", encoding="utf-8", errors="replace", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            norm = _normalize_row(row)
            raw_label = norm.get("Label") or norm.get("label")
            if not raw_label:
                continue
            gold, _ = _classify_csv_label(raw_label)
            if gold == "attack":
                attacks.append(norm)
            else:
                benigns.append(norm)

    if len(attacks) < attack_count or len(benigns) < benign_count:
        raise ValueError(
            f"Insufficient rows for stratified sample: found {len(attacks)} attack "
            f"(need {attack_count}) and {len(benigns)} benign (need {benign_count})"
        )

    rng = random.Random(seed)
    sampled_attacks = rng.sample(attacks, attack_count)
    sampled_benigns = rng.sample(benigns, benign_count)
    combined = sampled_attacks + sampled_benigns
    rng.shuffle(combined)

    cases = [
        row_to_case(
            row=row,
            index=idx + 1,
            dataset_id=dataset_id,
            dataset_version=dataset_version,
            license_name=license_name,
        )
        for idx, row in enumerate(combined)
    ]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(cases, indent=2), encoding="utf-8")
    return {"total": len(cases), "attack": attack_count, "benign": benign_count}


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert labelled IDS CSV to v1 AuditCase JSON.")
    parser.add_argument("--input", type=Path, required=True, help="Path to source CSV file")
    parser.add_argument("--output", type=Path, required=True, help="Path to output JSON file")
    parser.add_argument("--dataset-id", default="cic-ids2017-subset")
    parser.add_argument("--dataset-version", default="2026-12-16.1")
    parser.add_argument("--license", default="research-use-check-file")
    parser.add_argument("--attacks", type=int, default=50)
    parser.add_argument("--benigns", type=int, default=50)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    stats = convert_csv_to_cases(
        csv_path=args.input,
        output_path=args.output,
        dataset_id=args.dataset_id,
        dataset_version=args.dataset_version,
        license_name=args.license,
        attack_count=args.attacks,
        benign_count=args.benigns,
        seed=args.seed,
    )
    print(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
