"""Generate 100 realistic CIC-IDS2017-style mixed cases (50 attack + 50 benign) with TCP flags."""
from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ops.seed.convert_dataset import convert_csv_to_cases  # noqa: E402

ATTACK_PROFILES = [
    ("DDoS", 80, "TCP", 14, 1, 0, 2, 0, 0, (45000, 120000), (150, 400)),
    ("PortScan", 22, "TCP", 1, 0, 0, 1, 0, 0, (500, 2500), (40, 64)),
    ("SSH-Patator", 22, "TCP", 2, 18, 1, 0, 6, 0, (2500, 9000), (84, 140)),
    ("FTP-Patator", 21, "TCP", 2, 14, 1, 1, 5, 0, (1800, 7500), (68, 120)),
    ("Web Attack - Sql Injection", 443, "TCP", 1, 12, 1, 0, 4, 0, (12000, 45000), (220, 680)),
    ("Bot", 8080, "TCP", 1, 8, 1, 0, 3, 0, (800, 3500), (96, 210)),
    ("Infiltration", 445, "TCP", 1, 22, 0, 0, 9, 1, (35000, 95000), (512, 1460)),
]

BENIGN_PROFILES = [
    ("BENIGN", 443, "TCP", 1, 14, 1, 0, 4, 0, (1500, 18000), (180, 920)),
    ("BENIGN", 53, "UDP", 0, 0, 0, 0, 0, 0, (120, 900), (64, 148)),
    ("BENIGN", 22, "TCP", 1, 10, 1, 0, 3, 0, (600, 4200), (96, 280)),
    ("BENIGN", 123, "UDP", 0, 0, 0, 0, 0, 0, (80, 400), (48, 76)),
    ("BENIGN", 80, "TCP", 1, 9, 1, 0, 2, 0, (900, 11000), (140, 640)),
]


def generate(out_json: Path, seed: int = 2026) -> dict[str, int]:
    rng = random.Random(seed)
    tmp_csv = out_json.with_suffix(".tmp.csv")
    headers = [
        "Source IP",
        "Destination IP",
        "Source Port",
        "Destination Port",
        "Protocol",
        "Flow Duration",
        "Total Fwd Packets",
        "Total Backward Packets",
        "Flow Bytes/s",
        "Flow Packets/s",
        "Average Packet Size",
        "Init_Win_bytes_forward",
        "SYN Flag Count",
        "FIN Flag Count",
        "RST Flag Count",
        "PSH Flag Count",
        "ACK Flag Count",
        "URG Flag Count",
        "Label",
    ]

    with tmp_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(headers)

        for i in range(50):
            label, dport, proto, syn, ack, fin, rst, psh, urg, bps_rng, pkt_rng = ATTACK_PROFILES[i % len(ATTACK_PROFILES)]
            src_ip = f"198.51.100.{rng.randint(10, 240)}"
            dst_ip = f"10.0.{rng.randint(1, 4)}.{rng.randint(10, 90)}"
            sport = rng.randint(1024, 65000)
            dur = rng.randint(1500, 850000)
            fwd = rng.randint(8, 120)
            bwd = rng.randint(0, 40)
            bps = round(rng.uniform(*bps_rng), 1)
            pps = round((fwd + bwd) / max(dur / 1_000_000, 0.001), 1)
            avg_pkt = round(rng.uniform(*pkt_rng), 1)
            win = rng.choice([256, 512, 1024, 8192, 29200])
            writer.writerow([
                src_ip, dst_ip, sport, dport, proto, dur, fwd, bwd, bps, pps, avg_pkt, win,
                syn, fin, rst, psh, ack, urg, label,
            ])

        for i in range(50):
            label, dport, proto, syn, ack, fin, rst, psh, urg, bps_rng, pkt_rng = BENIGN_PROFILES[i % len(BENIGN_PROFILES)]
            src_ip = f"10.8.0.{rng.randint(5, 180)}"
            dst_ip = f"10.0.{rng.randint(1, 4)}.{rng.randint(10, 90)}"
            sport = rng.randint(32768, 61000)
            dur = rng.randint(800, 420000)
            fwd = rng.randint(2, 35)
            bwd = rng.randint(2, 35)
            bps = round(rng.uniform(*bps_rng), 1)
            pps = round((fwd + bwd) / max(dur / 1_000_000, 0.001), 1)
            avg_pkt = round(rng.uniform(*pkt_rng), 1)
            win = rng.choice([14600, 29200, 64240])
            writer.writerow([
                src_ip, dst_ip, sport, dport, proto, dur, fwd, bwd, bps, pps, avg_pkt, win,
                syn, fin, rst, psh, ack, urg, label,
            ])

    stats = convert_csv_to_cases(
        csv_path=tmp_csv,
        output_path=out_json,
        dataset_id="cic-ids2017-realistic-100",
        dataset_version="2026-12-17.1",
        license_name="internal-cic-ids2017-schema-sample",
        attack_count=50,
        benign_count=50,
        seed=seed,
    )
    tmp_csv.unlink(missing_ok=True)
    return stats


if __name__ == "__main__":
    out = REPO_ROOT / "ops" / "seed" / "realistic-100.json"
    print(generate(out))
