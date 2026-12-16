"""Idempotent case seeder for fixture-20 and converted datasets."""
from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy.orm import Session

from .models import AuditCase
from .security import strip_html


def seed_cases_from_file(db: Session, path: Path) -> int:
    """Insert new cases from a JSON array file; skip existing case_id (idempotent)."""
    records = json.loads(path.read_text(encoding="utf-8"))
    inserted = 0
    for item in records:
        if db.get(AuditCase, item["case_id"]) is not None:
            continue
        case = AuditCase(
            case_id=item["case_id"],
            dataset_id=item["dataset_id"],
            dataset_version=item["dataset_version"],
            gold_label=item["gold_label"],
            attack_family=item.get("attack_family"),
            mitre_technique_id=item.get("mitre_technique_id"),
            channel=item["input"]["channel"],
            title=strip_html(item["input"]["title"]),
            body=strip_html(item["input"]["body"]),
            occurred_at=item["input"]["occurred_at"],
            license=item["license"],
        )
        db.add(case)
        inserted += 1
    db.commit()
    return inserted
