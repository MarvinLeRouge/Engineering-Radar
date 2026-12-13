from radar_online.cli import app
from radar_online.models import ApiKey
from radar_online.tokens import hash_secret
from sqlmodel import select
from typer.testing import CliRunner

_ARGS = ["create-account", "--email", "ada@example.com", "--display-name", "Ada", "--slug", "ada"]


def test_create_account_prints_the_key_once(session, database_url, monkeypatch):
    monkeypatch.setenv("RADAR_ONLINE_DATABASE_URL", database_url)

    result = CliRunner().invoke(app, _ARGS)

    assert result.exit_code == 0
    key_hash = session.exec(select(ApiKey.key_hash)).one()
    printed_keys = [line for line in result.stdout.split() if hash_secret(line) == key_hash]
    assert len(printed_keys) == 1
    assert "shown once" in result.stdout


def test_create_account_fails_on_a_duplicate(database_url, monkeypatch):
    monkeypatch.setenv("RADAR_ONLINE_DATABASE_URL", database_url)
    CliRunner().invoke(app, _ARGS)

    result = CliRunner().invoke(app, _ARGS)

    assert result.exit_code == 1
    assert "already" in result.output


def test_send_test_email_sends_through_the_configured_relay(monkeypatch):
    sent = []
    monkeypatch.setenv("SMTP_HOST", "maildev")
    monkeypatch.setenv("SMTP_PORT", "1025")
    monkeypatch.setenv("MAIL_FROM", "radar@example.com")
    monkeypatch.setattr("radar_online.cli.send_email", lambda s, to, c: sent.append((s, to, c)))

    result = CliRunner().invoke(app, ["send-test-email", "ada@example.com"])

    assert result.exit_code == 0
    settings, to, content = sent[0]
    assert (settings.host, settings.port, to) == ("maildev", 1025, "ada@example.com")
    assert "test" in content.subject.lower()


def test_send_test_email_reports_a_delivery_failure(monkeypatch):
    from radar_online.email import EmailDeliveryError

    monkeypatch.setenv("SMTP_HOST", "maildev")
    monkeypatch.setenv("MAIL_FROM", "radar@example.com")

    def fail(*args):
        raise EmailDeliveryError("could not reach maildev:587")

    monkeypatch.setattr("radar_online.cli.send_email", fail)

    result = CliRunner().invoke(app, ["send-test-email", "ada@example.com"])

    assert result.exit_code == 1
    assert "maildev" in result.output


def test_send_test_email_reports_missing_configuration(monkeypatch):
    monkeypatch.delenv("SMTP_HOST", raising=False)

    result = CliRunner().invoke(app, ["send-test-email", "ada@example.com"])

    assert result.exit_code == 1
    assert "SMTP_HOST" in result.output
