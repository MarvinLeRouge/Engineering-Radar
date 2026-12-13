"""Plain-text email sending over SMTP with verified TLS: implicit on 465, STARTTLS otherwise.

Only a local relay without credentials on a port other than 587 (Maildev) is reached in clear.
"""

from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import parseaddr

from radar_online.config import SmtpSettings
from radar_online.email_templates import EmailContent

_TIMEOUT_SECONDS = 10
_IMPLICIT_TLS_PORT = 465
_STARTTLS_PORT = 587

logger = logging.getLogger(__name__)


class EmailDeliveryError(RuntimeError):
    """Raised when the message is malformed, or the SMTP relay cannot be reached or refuses it."""


def _build_message(settings: SmtpSettings, to: str, content: EmailContent) -> EmailMessage:
    # One bare address only: a list or a display name would send one-time links elsewhere.
    name, address = parseaddr(to)
    if name or address != to or "@" not in address:
        raise ValueError("recipient must be a single bare email address")
    message = EmailMessage()
    message["From"] = settings.mail_from
    message["To"] = to
    message["Subject"] = content.subject
    message.set_content(content.body)
    return message


def _open_connection(settings: SmtpSettings, context: ssl.SSLContext) -> smtplib.SMTP:
    if settings.port == _IMPLICIT_TLS_PORT:
        return smtplib.SMTP_SSL(
            settings.host, settings.port, timeout=_TIMEOUT_SECONDS, context=context
        )
    return smtplib.SMTP(settings.host, settings.port, timeout=_TIMEOUT_SECONDS)


def _failure_reason(exc: Exception) -> str:
    # The SMTP code tells an auth failure from a refused sender; the server text may echo data.
    if isinstance(exc, smtplib.SMTPResponseException):
        return f"{type(exc).__name__} (SMTP {exc.smtp_code})"
    return type(exc).__name__


def send_email(settings: SmtpSettings, to: str, content: EmailContent) -> None:
    """Send one plain-text email; the body (it carries one-time links) is never logged."""
    context = ssl.create_default_context()
    needs_starttls = settings.port != _IMPLICIT_TLS_PORT and (
        settings.port == _STARTTLS_PORT or bool(settings.username)
    )
    try:
        message = _build_message(settings, to, content)
        with _open_connection(settings, context) as smtp:
            if needs_starttls:
                smtp.starttls(context=context)
            if settings.username:
                smtp.login(settings.username, settings.password)
            smtp.send_message(message, to_addrs=[to])
    except ValueError as exc:
        raise EmailDeliveryError(
            "Invalid recipient or header: one bare address, no newlines."
        ) from exc
    except (OSError, smtplib.SMTPException) as exc:
        raise EmailDeliveryError(
            f"Could not send email through {settings.host}:{settings.port}: {_failure_reason(exc)}"
        ) from exc
    logger.info("email sent")
