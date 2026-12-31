"""Fernet encryption at rest for enterprise AI provider API keys.

The master key is ALWAYS read from environment (MASTER_ENCRYPTION_KEY),
never stored in the database and never returned in API responses or logs.
"""
from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from .config import settings


def _derive_fernet(master_key: str | None = None) -> Fernet:
    raw = (master_key if master_key is not None else settings.master_encryption_key).strip()
    if not raw:
        if settings.cookie_secure:
            raise RuntimeError("MASTER_ENCRYPTION_KEY must be set in production")
        # Derive a deterministic dev-only key ONLY when unset locally; demo/prod MUST set MASTER_ENCRYPTION_KEY.
        raw = settings.session_secret
    try:
        return Fernet(raw.encode("utf-8"))
    except (ValueError, TypeError):
        # Accept any arbitrary passphrase by hashing to a 32-byte urlsafe Fernet key.
        digest = hashlib.sha256(raw.encode("utf-8")).digest()
        return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_api_key(plaintext_key: str, master_key: str | None = None) -> str:
    """Encrypt a plaintext API key for database storage."""
    if not plaintext_key or not plaintext_key.strip():
        raise ValueError("API key must not be empty")
    return _derive_fernet(master_key).encrypt(plaintext_key.strip().encode("utf-8")).decode("utf-8")


def decrypt_api_key(ciphertext: str, master_key: str | None = None) -> str:
    """Decrypt an API key inside the worker when calling the AI provider."""
    try:
        return _derive_fernet(master_key).decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Failed to decrypt API key (invalid master key or corrupted token)") from exc


def key_prefix(plaintext_key: str) -> str:
    """Return a short non-sensitive prefix for UI display."""
    cleaned = plaintext_key.strip()
    if len(cleaned) <= 8:
        return cleaned[:3] + "..."
    return cleaned[:7] + "..."
