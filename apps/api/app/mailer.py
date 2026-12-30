"""Transactional email helper using Resend API (swap to SMTP once configured)."""
from __future__ import annotations

import logging

from .config import settings

logger = logging.getLogger(__name__)


def send_verification_email(to_email: str, raw_token: str) -> bool:
    """Send a 30-minute single-use verification email via Resend if RESEND_API_KEY is set.

    Returns True if accepted by the provider, False if running in local/unconfigured mode.
    """
    if not settings.resend_api_key:
        logger.info("RESEND_API_KEY not configured; skipping outbound email to %s", to_email)
        return False

    import httpx

    verify_url = f"{settings.app_base_url.rstrip('/')}/?verify_token={raw_token}"
    text_body = (
        "Welcome to AI Agent Audit.\n\n"
        "Verify your email address using this single-use link (expires in 30 minutes):\n"
        f"{verify_url}\n\n"
        f"Or enter this verification code manually:\n{raw_token}\n\n"
        "If you did not create this account, you can safely ignore this email."
    )
    try:
        resp = httpx.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {settings.resend_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "from": settings.resend_from_email,
                "to": [to_email],
                "subject": "Verify your AI Agent Audit email",
                "text": text_body,
            },
            timeout=10.0,
        )
        if resp.status_code >= 300:
            logger.warning("Resend returned %s for %s", resp.status_code, to_email)
            return False
        return True
    except Exception as exc:
        logger.warning("Failed to send verification email via Resend: %s", type(exc).__name__)
        return False
