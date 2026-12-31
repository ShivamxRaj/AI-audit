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
    master_encryption_key: str = os.getenv("MASTER_ENCRYPTION_KEY", "")
    max_upload_bytes: int = int(os.getenv("MAX_UPLOAD_BYTES", str(2 * 1024 * 1024)))
    max_ingest_bytes: int = int(os.getenv("MAX_INGEST_BYTES", str(256 * 1024)))
    max_failed_logins: int = int(os.getenv("MAX_FAILED_LOGINS", "5"))
    lockout_seconds: int = int(os.getenv("LOCKOUT_SECONDS", "300"))
    max_calls_per_job: int = int(os.getenv("MAX_CALLS_PER_JOB", "500"))
    resend_api_key: str = os.getenv("RESEND_API_KEY", "")
    resend_from_email: str = os.getenv("RESEND_FROM_EMAIL", "onboarding@resend.dev")
    smtp_host: str = os.getenv("SMTP_HOST", "")
    smtp_port: int = int(os.getenv("SMTP_PORT", "465"))
    smtp_user: str = os.getenv("SMTP_USER", "")
    smtp_password: str = os.getenv("SMTP_PASSWORD", "")
    smtp_from_email: str = os.getenv("SMTP_FROM_EMAIL", "")
    smtp_use_ssl: bool = os.getenv("SMTP_USE_SSL", "true").lower() == "true"
    app_base_url: str = os.getenv("APP_BASE_URL", "https://13.127.67.103.sslip.io")


settings = Settings()
