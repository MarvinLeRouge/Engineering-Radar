import smtplib
import ssl

import pytest
from radar_online.config import (
    MissingSmtpConfigError,
    SmtpSettings,
    get_admin_email,
    get_smtp_settings,
)
from radar_online.email import EmailDeliveryError, send_email
from radar_online.email_templates import (
    EmailContent,
    confirm_email,
    key_regeneration,
    key_reveal,
    refusal,
    review_request,
)

_SMTP_ENV = {
    "SMTP_HOST": "smtp.example.com",
    "SMTP_PORT": "587",
    "SMTP_USERNAME": "user",
    "SMTP_PASSWORD": "secret",
    "MAIL_FROM": "radar@example.com",
}


class FakeSmtp:
    """Records what send_email does with the SMTP connection."""

    instances: list[FakeSmtp] = []

    def __init__(
        self, host: str, port: int, timeout: float, context: ssl.SSLContext | None = None
    ) -> None:
        self.host, self.port, self.timeout = host, port, timeout
        self.contexts = [context] if context else []
        self.calls: list[str] = []
        self.sent: list = []
        FakeSmtp.instances.append(self)

    def __enter__(self) -> FakeSmtp:
        return self

    def __exit__(self, *exc: object) -> None:
        self.calls.append("quit")

    def starttls(self, context: ssl.SSLContext) -> None:
        self.contexts.append(context)
        self.calls.append("starttls")

    def login(self, username: str, password: str) -> None:
        self.calls.append(f"login:{username}")

    def send_message(self, message, to_addrs: list[str]) -> None:
        assert to_addrs == [message["To"]]
        self.sent.append(message)


@pytest.fixture
def fake_smtp(monkeypatch: pytest.MonkeyPatch) -> type[FakeSmtp]:
    FakeSmtp.instances = []
    monkeypatch.setattr(smtplib, "SMTP", FakeSmtp)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSmtp)
    return FakeSmtp


def _settings(port: int = 587, username: str = "user") -> SmtpSettings:
    return SmtpSettings(
        host="smtp.example.com",
        port=port,
        username=username,
        password="secret",
        mail_from="radar@example.com",
    )


def test_get_smtp_settings_reads_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in _SMTP_ENV.items():
        monkeypatch.setenv(name, value)

    assert get_smtp_settings() == _settings()


def test_get_smtp_settings_defaults_to_port_587_without_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SMTP_HOST", "maildev")
    monkeypatch.setenv("MAIL_FROM", "radar@example.com")
    for name in ("SMTP_PORT", "SMTP_USERNAME", "SMTP_PASSWORD"):
        monkeypatch.delenv(name, raising=False)

    settings = get_smtp_settings()

    assert (settings.port, settings.username, settings.password) == (587, "", "")


@pytest.mark.parametrize("port", ["abc", "0", "65536", "²"])
def test_get_smtp_settings_rejects_an_invalid_port(
    monkeypatch: pytest.MonkeyPatch, port: str
) -> None:
    for name, value in _SMTP_ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("SMTP_PORT", port)

    with pytest.raises(MissingSmtpConfigError, match="SMTP_PORT"):
        get_smtp_settings()


@pytest.mark.parametrize("missing", ["SMTP_HOST", "MAIL_FROM"])
def test_get_smtp_settings_requires_host_and_sender(
    monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    for name, value in _SMTP_ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv(missing, "")

    with pytest.raises(MissingSmtpConfigError, match=missing):
        get_smtp_settings()


def test_get_admin_email(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RADAR_ONLINE_ADMIN_EMAIL", "admin@example.com")
    assert get_admin_email() == "admin@example.com"

    monkeypatch.delenv("RADAR_ONLINE_ADMIN_EMAIL")
    with pytest.raises(MissingSmtpConfigError, match="RADAR_ONLINE_ADMIN_EMAIL"):
        get_admin_email()


def test_send_email_uses_starttls_and_login_on_port_587(fake_smtp: type[FakeSmtp]) -> None:
    send_email(_settings(), "ada@example.com", EmailContent("Hello", "Body text"))

    smtp = fake_smtp.instances[0]
    assert (smtp.host, smtp.port) == ("smtp.example.com", 587)
    assert smtp.calls == ["starttls", "login:user", "quit"]
    assert smtp.contexts[0].verify_mode == ssl.CERT_REQUIRED
    message = smtp.sent[0]
    assert message["To"] == "ada@example.com"
    assert message["From"] == "radar@example.com"
    assert message["Subject"] == "Hello"
    assert message.get_content().strip() == "Body text"


def test_send_email_uses_implicit_tls_on_port_465(
    monkeypatch: pytest.MonkeyPatch, fake_smtp: type[FakeSmtp]
) -> None:
    class NoPlainSmtp(FakeSmtp):
        def __init__(self, *args: object, **kwargs: object) -> None:
            raise AssertionError("port 465 must use SMTP_SSL")

    monkeypatch.setattr(smtplib, "SMTP", NoPlainSmtp)

    send_email(_settings(port=465), "ada@example.com", EmailContent("Hello", "Body"))

    smtp = fake_smtp.instances[0]
    assert smtp.calls == ["login:user", "quit"]
    assert smtp.contexts[0].verify_mode == ssl.CERT_REQUIRED


def test_send_email_never_logs_in_without_tls(fake_smtp: type[FakeSmtp]) -> None:
    send_email(_settings(port=2525), "ada@example.com", EmailContent("Hi", "Body"))

    assert fake_smtp.instances[0].calls == ["starttls", "login:user", "quit"]


@pytest.mark.parametrize(
    "to", ["a@b.c\nBcc: x@y.z", "victim@x.com, attacker@y.com", "Ada <ada@x.com>", "not-an-address"]
)
def test_send_email_accepts_a_single_bare_recipient_only(
    fake_smtp: type[FakeSmtp], to: str
) -> None:
    with pytest.raises(EmailDeliveryError, match="recipient"):
        send_email(_settings(), to, EmailContent("Hi", "Body"))

    assert fake_smtp.instances == []


def test_header_newline_in_subject_is_rejected(fake_smtp: type[FakeSmtp]) -> None:
    with pytest.raises(EmailDeliveryError, match="header"):
        send_email(_settings(), "ada@example.com", EmailContent("Hi\nBcc: x@y.z", "Body"))


def test_smtp_settings_repr_hides_the_password() -> None:
    assert "secret" not in repr(_settings())


def test_send_email_reports_the_smtp_code(monkeypatch: pytest.MonkeyPatch) -> None:
    class RefusingSmtp(FakeSmtp):
        def login(self, username: str, password: str) -> None:
            raise smtplib.SMTPAuthenticationError(535, b"bad credentials secret-ish")

    monkeypatch.setattr(smtplib, "SMTP", RefusingSmtp)

    with pytest.raises(EmailDeliveryError, match="535") as excinfo:
        send_email(_settings(), "ada@example.com", EmailContent("Hi", "Body"))

    assert "secret-ish" not in str(excinfo.value)


def test_send_email_skips_tls_and_login_for_a_local_relay(fake_smtp: type[FakeSmtp]) -> None:
    send_email(_settings(port=1025, username=""), "ada@example.com", EmailContent("Hi", "Body"))

    assert fake_smtp.instances[0].calls == ["quit"]


def test_send_email_wraps_smtp_failures_without_leaking_the_body(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise ConnectionRefusedError("connection refused")

    monkeypatch.setattr(smtplib, "SMTP", refuse)

    with pytest.raises(EmailDeliveryError) as excinfo:
        send_email(_settings(), "ada@example.com", EmailContent("Hi", "secret-link"))

    assert "secret-link" not in str(excinfo.value)
    assert "smtp.example.com" in str(excinfo.value)


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        (confirm_email("Ada", "https://x/confirm-email?token=t1"), "confirm-email?token=t1"),
        (
            review_request("Ada", "ada@example.com", "ada", "Hi!", "https://x/review?token=t2"),
            "review?token=t2",
        ),
        (key_reveal("Ada", "https://x/reveal-key?token=t3"), "reveal-key?token=t3"),
        (key_regeneration("Ada", "https://x/lost-key?token=t4"), "lost-key?token=t4"),
    ],
)
def test_templates_with_a_link_contain_it(content: EmailContent, expected: str) -> None:
    assert content.subject
    assert expected in content.body


def test_review_request_lists_the_request_details() -> None:
    content = review_request("Ada", "ada@example.com", "ada", "Please", "https://x/review")

    for detail in ("Ada", "ada@example.com", "ada", "Please"):
        assert detail in content.body


def test_review_request_without_a_message() -> None:
    content = review_request("Ada", "ada@example.com", "ada", None, "https://x/review")

    assert "(none)" in content.body


def test_refusal_has_no_link() -> None:
    content = refusal("Ada")

    assert "Ada" in content.body
    assert "http" not in content.body
