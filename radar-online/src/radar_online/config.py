"""Environment-based configuration accessors for radar-online."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


class MissingDatabaseUrlError(RuntimeError):
    """Raised when RADAR_ONLINE_DATABASE_URL is not set."""


def get_database_url() -> str:
    """Return RADAR_ONLINE_DATABASE_URL, raising MissingDatabaseUrlError if it is unset or empty."""
    url = os.environ.get("RADAR_ONLINE_DATABASE_URL")
    if not url:
        raise MissingDatabaseUrlError(
            "RADAR_ONLINE_DATABASE_URL must be set explicitly; radar-online never assumes "
            "a default database location."
        )
    return url


class MissingSmtpConfigError(RuntimeError):
    """Raised when a required email setting is unset, empty or malformed."""


@dataclass(frozen=True)
class SmtpSettings:
    """Connection settings of the SMTP relay (Brevo in production, Maildev locally)."""

    host: str
    port: int
    username: str
    password: str = field(repr=False)
    mail_from: str


def _required(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise MissingSmtpConfigError(f"{name} must be set to send emails.")
    return value


def get_smtp_settings() -> SmtpSettings:
    """Read SMTP_HOST, SMTP_PORT (default 587), SMTP_USERNAME, SMTP_PASSWORD and MAIL_FROM."""
    raw_port = os.environ.get("SMTP_PORT") or "587"
    try:
        port = int(raw_port)
    except ValueError:
        port = 0
    if not 0 < port < 65536:
        raise MissingSmtpConfigError(f"SMTP_PORT must be a port number, got {raw_port!r}.")
    return SmtpSettings(
        host=_required("SMTP_HOST"),
        port=port,
        username=os.environ.get("SMTP_USERNAME", ""),
        password=os.environ.get("SMTP_PASSWORD", ""),
        mail_from=_required("MAIL_FROM"),
    )


def get_admin_email() -> str:
    """Return RADAR_ONLINE_ADMIN_EMAIL, the address receiving registration reviews."""
    return _required("RADAR_ONLINE_ADMIN_EMAIL")


def get_public_url() -> str:
    """Return RADAR_ONLINE_PUBLIC_URL without a trailing slash, the base of emailed links."""
    return _required("RADAR_ONLINE_PUBLIC_URL").rstrip("/")
