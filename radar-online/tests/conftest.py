import os
import smtplib
import ssl
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

RADAR_ONLINE_ROOT = Path(__file__).resolve().parents[1]
ALEMBIC_INI = RADAR_ONLINE_ROOT / "alembic.ini"
ALEMBIC_SCRIPT_LOCATION = RADAR_ONLINE_ROOT / "alembic"


def run_migrations(database_url: str) -> None:
    """Upgrade the database at `database_url` to radar-online's latest migration."""
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("script_location", str(ALEMBIC_SCRIPT_LOCATION))
    previous_url = os.environ.get("RADAR_ONLINE_DATABASE_URL")
    os.environ["RADAR_ONLINE_DATABASE_URL"] = database_url
    try:
        command.upgrade(config, "head")
    finally:
        if previous_url is None:
            del os.environ["RADAR_ONLINE_DATABASE_URL"]
        else:
            os.environ["RADAR_ONLINE_DATABASE_URL"] = previous_url


@pytest.fixture
def database_url(tmp_path: Path) -> str:
    """A migrated, throwaway SQLite database, never the real one."""
    url = f"sqlite:///{tmp_path / 'radar-online.db'}"
    run_migrations(url)
    return url


@pytest.fixture
def session(database_url: str):
    """A session on the migrated throwaway database."""
    from radar_core.db import get_engine
    from sqlmodel import Session

    engine = get_engine(database_url)
    with Session(engine) as db_session:
        yield db_session
    engine.dispose()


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
