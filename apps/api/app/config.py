"""Application configuration loaded from environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass


def _normalize_db_url(url: str) -> str:
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql://") and "+psycopg" not in url:
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


@dataclass(frozen=True)
class Settings:
    database_url: str = _normalize_db_url(os.getenv("DATABASE_URL", "sqlite:///./local_audit.db"))
    session_secret: str = os.getenv("SESSION_SECRET", "dev-only-insecure-secret-change-me")
    session_ttl_seconds: int = int(os.getenv("SESSION_TTL_SECONDS", str(8 * 3600)))
    cookie_secure: bool = os.getenv("COOKIE_SECURE", "false").lower() == "true"
    serve_web_dist: bool = os.getenv("SERVE_WEB_DIST", "false").lower() == "true"
    auto_seed_demo: bool = os.getenv("AUTO_SEED_DEMO", "false").lower() == "true"
    max_ingest_bytes: int = int(os.getenv("MAX_INGEST_BYTES", str(256 * 1024)))
    max_failed_logins: int = int(os.getenv("MAX_FAILED_LOGINS", "5"))
    lockout_seconds: int = int(os.getenv("LOCKOUT_SECONDS", "300"))


settings = Settings()
