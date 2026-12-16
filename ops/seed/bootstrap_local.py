"""Bootstrap local database with fixture-20 cases, dev users, and a dev agent key.

LOCAL DEVELOPMENT ONLY. Never use these dev passwords in demo or production.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from apps.api.app.db import Base, SessionLocal, engine  # noqa: E402
from apps.api.app.models import AgentKey, User  # noqa: E402
from apps.api.app.security import generate_agent_key, hash_password  # noqa: E402
from apps.api.app.seed import seed_cases_from_file  # noqa: E402

DEV_USERS = [
    ("admin@company.local", "Local Admin", "admin", "AdminLocal123!"),
    ("analyst@company.local", "Local Analyst", "analyst", "AnalystLocal123!"),
    ("manager@company.local", "Local Manager", "manager", "ManagerLocal123!"),
]


def bootstrap(cases_path: Path) -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        inserted_cases = seed_cases_from_file(db, cases_path)
        admin_user: User | None = None
        created_users = 0
        for email, name, role, password in DEV_USERS:
            existing = db.query(User).filter(User.email == email).first()
            if existing is None:
                user = User(
                    email=email,
                    name=name,
                    role=role,
                    password_hash=hash_password(password),
                )
                db.add(user)
                db.flush()
                created_users += 1
                existing = user
            if role == "admin":
                admin_user = existing

        raw_key = None
        if admin_user is not None and db.query(AgentKey).filter(AgentKey.name == "local-standin").first() is None:
            raw_key, prefix, key_hash = generate_agent_key()
            db.add(
                AgentKey(
                    name="local-standin",
                    prefix=prefix,
                    key_hash=key_hash,
                    created_by=admin_user.id,
                )
            )
        db.commit()

    print(f"Seeded {inserted_cases} new cases, created {created_users} dev users.")
    print("Dev logins:")
    for email, _name, role, password in DEV_USERS:
        print(f"  [{role}] {email} / {password}")
    if raw_key:
        print(f"Stand-in agent key (copy for apps/standin/standin.py): {raw_key}")
    else:
        print("Stand-in agent key 'local-standin' already exists.")


if __name__ == "__main__":
    fixture = Path(os.getenv("SEED_FILE", str(REPO_ROOT / "ops" / "seed" / "fixture-20.json")))
    bootstrap(fixture)
