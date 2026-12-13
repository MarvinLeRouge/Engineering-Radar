"""Plain-text email templates, one per account flow (design doc section 5)."""

from __future__ import annotations

from dataclasses import dataclass

_SIGNATURE = "\n\n-- \nEngineering-Radar online\n"


@dataclass(frozen=True)
class EmailContent:
    """Subject and plain-text body of one email."""

    subject: str
    body: str


def confirm_email(display_name: str, link: str) -> EmailContent:
    """Ask a new registrant to confirm their address (link valid 48 hours)."""
    return EmailContent(
        "Confirm your Engineering-Radar email address",
        f"Hello {display_name},\n\n"
        "Someone asked for an Engineering-Radar account with this address. "
        "To confirm it, open the link below and press the confirmation button "
        "(valid for 48 hours):\n\n"
        f"{link}\n\n"
        "If you did not ask for it, ignore this email: nothing will happen." + _SIGNATURE,
    )


def review_request(
    display_name: str, email: str, slug: str, message: str | None, link: str
) -> EmailContent:
    """Tell the admin a confirmed registration waits for review (link valid 7 days)."""
    return EmailContent(
        f"Registration request: {slug}",
        "A registration request has confirmed its email address.\n\n"
        f"Display name: {display_name}\n"
        f"Email: {email}\n"
        f"Slug: {slug}\n"
        f"Message: {message or '(none)'}\n\n"
        f"Accept or refuse it here (valid for 7 days):\n\n{link}" + _SIGNATURE,
    )


def key_reveal(display_name: str, link: str) -> EmailContent:
    """Tell an accepted user how to get their first API key (link valid 24 hours, single use)."""
    return EmailContent(
        "Your Engineering-Radar account is active",
        f"Hello {display_name},\n\n"
        "Your account has been accepted. Open the link below to display your API key "
        "once (valid for 24 hours, single use):\n\n"
        f"{link}" + _SIGNATURE,
    )


def refusal(display_name: str) -> EmailContent:
    """Tell a registrant their request was refused."""
    return EmailContent(
        "Your Engineering-Radar registration request",
        f"Hello {display_name},\n\nYour registration request was not accepted." + _SIGNATURE,
    )


def key_regeneration(display_name: str, link: str) -> EmailContent:
    """Send a lost-key regeneration link (valid 24 hours, revokes previous keys)."""
    return EmailContent(
        "Regenerate your Engineering-Radar API key",
        f"Hello {display_name},\n\n"
        "A new API key was requested for your account. Open the link below to generate it "
        "(valid for 24 hours, single use). Generating it revokes every previous key:\n\n"
        f"{link}\n\n"
        "If you did not ask for it, ignore this email: your current key keeps working."
        + _SIGNATURE,
    )


def smtp_check() -> EmailContent:
    """Check that the SMTP relay delivers mail (`radar-online send-test-email`)."""
    return EmailContent(
        "Engineering-Radar test email",
        "This is a test email from radar-online. SMTP delivery works." + _SIGNATURE,
    )
