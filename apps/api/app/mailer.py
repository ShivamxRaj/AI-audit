"""Transactional email helper supporting SMTP (e.g. Zoho India) and Resend API fallback."""
from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from email.utils import formataddr

from .config import settings

logger = logging.getLogger(__name__)


def email_provider_configured() -> bool:
    return bool((settings.smtp_host and settings.smtp_user and settings.smtp_password) or settings.resend_api_key)


def _send_via_smtp(to_email: str, subject: str, text_body: str) -> bool:
    from_addr = settings.smtp_from_email or settings.smtp_user
    msg = EmailMessage()
    msg["From"] = from_addr if "<" in from_addr else formataddr(("AI Agent Audit", from_addr))
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(text_body)

    try:
        if settings.smtp_use_ssl or settings.smtp_port == 465:
            with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=15) as server:
                server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
                server.starttls()
                server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(msg)
        return True
    except Exception as exc:
        logger.warning("Failed to send verification email via SMTP: %s", type(exc).__name__)
        return False


def _send_email(to_email: str, subject: str, text_body: str) -> bool:
    if settings.smtp_host and settings.smtp_user and settings.smtp_password:
        return _send_via_smtp(to_email, subject, text_body)

    if not settings.resend_api_key:
        logger.info("No SMTP/Resend provider configured; skipping outbound email to %s", to_email)
        return False

    import httpx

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
                "subject": subject,
                "text": text_body,
            },
            timeout=10.0,
        )
        if resp.status_code >= 300:
            logger.warning("Resend returned %s for %s", resp.status_code, to_email)
            return False
        return True
    except Exception as exc:
        logger.warning("Failed to send email via Resend: %s", type(exc).__name__)
        return False


def send_verification_email(to_email: str, raw_token: str) -> bool:
    """Send a 30-minute single-use verification email via SMTP (preferred) or Resend API."""
    verify_url = f"{settings.app_base_url.rstrip('/')}/?verify_token={raw_token}"
    subject = "Verify your AI Agent Audit email"
    text_body = (
        "Welcome to AI Agent Audit.\n\n"
        "Verify your email address using this single-use link (expires in 30 minutes):\n"
        f"{verify_url}\n\n"
        f"Or enter this verification code manually:\n{raw_token}\n\n"
        "If you did not create this account, you can safely ignore this email."
    )
    return _send_email(to_email, subject, text_body)


def send_password_reset_email(to_email: str, raw_token: str) -> bool:
    """Send a 30-minute single-use password reset email via SMTP (preferred) or Resend API."""
    reset_url = f"{settings.app_base_url.rstrip('/')}/?reset_token={raw_token}"
    subject = "Reset your AI Agent Audit password"
    text_body = (
        "We received a request to reset your AI Agent Audit password.\n\n"
        "Use this single-use link to choose a new password (expires in 30 minutes):\n"
        f"{reset_url}\n\n"
        f"Or enter this reset code manually:\n{raw_token}\n\n"
        "If you did not request a password reset, you can safely ignore this email — your password will stay unchanged."
    )
    return _send_email(to_email, subject, text_body)
