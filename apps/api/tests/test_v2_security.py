"""Unit tests for Phase 1 v2 security foundation: Fernet encryption & SSRF protection."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from apps.api.app.crypto import decrypt_api_key, encrypt_api_key, key_prefix  # noqa: E402
from apps.api.app.ssrf import validate_external_https_url  # noqa: E402


def test_fernet_round_trip_and_wrong_master_key() -> None:
    secret = "sk-example-secret-value-12345"
    ct = encrypt_api_key(secret, master_key="master-key-alpha")
    assert ct != secret
    assert secret not in ct
    assert decrypt_api_key(ct, master_key="master-key-alpha") == secret
    assert key_prefix(secret) == "sk-exam..."

    with pytest.raises(ValueError, match="Failed to decrypt"):
        decrypt_api_key(ct, master_key="wrong-master-key")


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://api.deepseek.com/v1",
        "file:///etc/passwd",
        "https://user:pass@api.deepseek.com",
        "https://localhost/v1",
        "https://127.0.0.1/v1",
        "https://10.0.0.1/v1",
        "https://172.16.0.5/v1",
        "https://192.168.1.10/v1",
        "https://169.254.169.254/latest/meta-data",
        "https://[::1]/v1",
        "https://internal-db.internal/v1",
        "https://printer.local/v1",
    ],
)
def test_ssrf_blocks_non_https_and_internal_targets(bad_url: str) -> None:
    with pytest.raises(ValueError):
        validate_external_https_url(bad_url, resolve_dns=False)


def test_ssrf_allows_public_https_endpoint() -> None:
    url = "https://api.deepseek.com/chat/completions"
    assert validate_external_https_url(url, resolve_dns=False) == url
