"""Admin command line for radar-online: `create-account`, `backup` and `send-test-email`."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import sentry_sdk
import typer
from radar_core.db import get_engine, get_session
from radar_core.observability import configure_logging, init_error_tracking

from radar_online.accounts import AccountCreationError, create_active_account
from radar_online.backup import DEFAULT_KEEP, BackupError, backup_database
from radar_online.config import MissingSmtpConfigError, get_database_url, get_smtp_settings
from radar_online.email import EmailDeliveryError, send_email
from radar_online.email_templates import smtp_check

app = typer.Typer(no_args_is_help=True)


@app.callback()
def main() -> None:
    """Administer radar-online accounts."""


@app.command("create-account")
def create_account(
    email: Annotated[str, typer.Option(help="Owner's email address")],
    display_name: Annotated[str, typer.Option(help="Public name, 1 to 100 characters")],
    slug: Annotated[str, typer.Option(help="Public namespace: lowercase letters, digits, -")],
) -> None:
    """Create an active account and print its first API key, shown once."""
    engine = get_engine(get_database_url())
    session = get_session(engine)
    try:
        key = create_active_account(session, email=email, display_name=display_name, slug=slug)
    except AccountCreationError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc
    finally:
        session.close()
        engine.dispose()
    typer.echo(f"Account {slug!r} created. API key (shown once, store it now):")
    typer.echo(key)


@app.command()
def backup(
    target_dir: Annotated[Path, typer.Argument(help="Folder receiving the backups")],
    keep: Annotated[int, typer.Option(min=1, help="Backups kept in the folder")] = DEFAULT_KEEP,
) -> None:
    """Write a consistent copy of the database and keep only the most recent backups."""
    try:
        written = backup_database(get_database_url(), target_dir, keep=keep)
    except BackupError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc
    typer.echo(f"Backup written to {written}")


@app.command("send-test-email")
def send_test_email(
    to: Annotated[str, typer.Argument(help="Recipient of the test email")],
) -> None:
    """Send a test email through the configured SMTP relay."""
    try:
        send_email(get_smtp_settings(), to, smtp_check())
    except (MissingSmtpConfigError, EmailDeliveryError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc
    typer.echo(f"Test email sent to {to}")


def entrypoint() -> None:
    """Console-script entry point: run the CLI, reporting unexpected crashes to Sentry."""
    configure_logging()
    init_error_tracking()
    try:
        app()
    # Typer swaps sys.excepthook on every call, so Sentry's own hook never fires.
    except Exception:
        sentry_sdk.capture_exception()
        raise
