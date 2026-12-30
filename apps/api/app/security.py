"""Authentication, RBAC, agent-key validation, and HTML stripping utilities."""
from __future__ import annotations

import hashlib
import hmac
import html
import re
import secrets
import time
from collections.abc import Callable

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Cookie, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import AgentKey, User

SESSION_COOKIE_NAME = "audit_session"
_PASSWORD_HASHER = PasswordHasher()
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def hash_password(password: str) -> str:
    return _PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _PASSWORD_HASHER.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def hash_agent_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def generate_agent_key() -> tuple[str, str, str]:
    """Return (raw_key, prefix, sha256_hash)."""
    raw_key = f"agk_{secrets.token_urlsafe(32)}"
    return raw_key, raw_key[:12], hash_agent_key(raw_key)


def strip_html(text: str) -> str:
    """Strip HTML tags and unescape entities so alert/step text is stored as plain text."""
    without_tags = _HTML_TAG_RE.sub("", text)
    return html.unescape(without_tags)


def create_session_token(user_id: str) -> str:
    exp = int(time.time()) + settings.session_ttl_seconds
    payload = f"{user_id}.{exp}"
    sig = hmac.new(
        settings.session_secret.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{payload}.{sig}"


def verify_session_token(token: str) -> str | None:
    parts = token.split(".")
    if len(parts) != 3:
        return None
    user_id, exp_str, sig = parts
    try:
        exp = int(exp_str)
    except ValueError:
        return None
    if exp < int(time.time()):
        return None
    payload = f"{user_id}.{exp_str}"
    expected_sig = hmac.new(
        settings.session_secret.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None
    return user_id


def get_current_user(
    session_token: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> User:
    if not session_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    user_id = verify_session_token(session_token)
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session")
    user = db.get(User, user_id)
    if not user or user.role not in {"analyst", "manager", "admin"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
    if getattr(user, "email_verified", 1) != 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Please verify your email address before accessing the dashboard.",
        )
    return user


def require_role(*allowed_roles: str) -> Callable[[User], User]:
    allowed = frozenset(allowed_roles)

    def _dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role")
        return user

    return _dependency


def require_agent_key(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> AgentKey:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bearer agent key required")
    raw_key = authorization.removeprefix("Bearer ").strip()
    if not raw_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bearer agent key required")
    key_hash = hash_agent_key(raw_key)
    key = db.query(AgentKey).filter(AgentKey.key_hash == key_hash).first()
    if not key or key.revoked_at is not None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or revoked agent key")
    return key
