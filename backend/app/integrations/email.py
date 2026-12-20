"""Transactional email abstraction for verification and password reset links.

In development without an SMTP provider configured, messages are logged cleanly
so local testing can inspect flows without leaking tokens in production responses.
"""

import logging

from app.core.config import Settings

logger = logging.getLogger(__name__)


class EmailService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def send_verification_email(self, *, to_email: str, raw_token: str) -> None:
        verify_url = f"{self._settings.frontend_url.rstrip('/')}/verify-email?token={raw_token}"
        if self._settings.environment == "production":
            logger.info("Verification email queued for %s (SMTP provider pending).", to_email)
        else:
            logger.info("[DEV EMAIL] Verify email for %s: %s", to_email, verify_url)

    def send_password_reset_email(self, *, to_email: str, raw_token: str) -> None:
        reset_url = f"{self._settings.frontend_url.rstrip('/')}/reset-password?token={raw_token}"
        if self._settings.environment == "production":
            logger.info("Password reset email queued for %s (SMTP provider pending).", to_email)
        else:
            logger.info("[DEV EMAIL] Reset password for %s: %s", to_email, reset_url)

    def send_return_status_email(
        self, *, to_email: str, return_number: str, order_number: str, status: str, note: str | None
    ) -> None:
        msg = f"Return #{return_number} (Order #{order_number}) is now {status}."
        if note:
            msg = f"{msg} Note: {note}"
        if self._settings.environment == "production":
            logger.info("Return status email queued for %s: %s", to_email, msg)
        else:
            logger.info("[DEV EMAIL] Return update for %s: %s", to_email, msg)

    def send_support_update_email(
        self, *, to_email: str, subject: str, status: str, note: str | None
    ) -> None:
        msg = f"Support inquiry '{subject}' status updated to {status}."
        if note:
            msg = f"{msg} Note: {note}"
        if self._settings.environment == "production":
            logger.info("Support update email queued for %s: %s", to_email, msg)
        else:
            logger.info("[DEV EMAIL] Support update for %s: %s", to_email, msg)
