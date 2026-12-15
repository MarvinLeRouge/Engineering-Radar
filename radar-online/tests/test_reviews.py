from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from conftest import FakeSmtp
from fastapi.testclient import TestClient
from radar_online.main import app
from radar_online.models import ActionToken, ActionTokenPurpose, ApiKey, User, UserStatus
from radar_online.registration import issue_token
from sqlmodel import select

INVALID_LINK = {"detail": "This link is invalid, expired or already used."}
REVIEW = ActionTokenPurpose.REVIEW_REQUEST


@pytest.fixture
def client(database_url, monkeypatch, fake_smtp):
    monkeypatch.setenv("RADAR_ONLINE_DATABASE_URL", database_url)
    monkeypatch.setenv("RADAR_ONLINE_PUBLIC_URL", "https://radar.example.com")
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_PORT", "1025")
    monkeypatch.setenv("MAIL_FROM", "radar@example.com")
    return TestClient(app)


def _pending(session, status=UserStatus.PENDING_APPROVAL, ttl=timedelta(days=7), purpose=REVIEW):
    user = User(
        email="ada@example.com",
        display_name="Ada",
        slug="ada",
        message="I publish Summit-Stats.",
        status=status,
    )
    session.add(user)
    session.flush()
    token = issue_token(session, user, purpose, ttl)
    session.commit()
    return user, token


def _sent(fake_smtp: type[FakeSmtp]) -> list:
    return [message for smtp in fake_smtp.instances for message in smtp.sent]


def _user(session) -> User:
    session.expire_all()
    return session.exec(select(User)).one()


def test_lookup_shows_the_request_without_using_the_link(client, session):
    _, token = _pending(session)

    first = client.post("/api/reviews/lookup", json={"token": token})
    second = client.post("/api/reviews/lookup", json={"token": token})

    assert first.status_code == second.status_code == 200
    body = first.json()
    assert {key: body[key] for key in ("display_name", "email", "slug", "message")} == {
        "display_name": "Ada",
        "email": "ada@example.com",
        "slug": "ada",
        "message": "I publish Summit-Stats.",
    }
    assert "created_at" in body
    session.expire_all()
    assert session.exec(select(ActionToken)).one().used_at is None


@pytest.mark.parametrize("path", ["/api/reviews/lookup", "/api/reviews/decision"])
@pytest.mark.parametrize(
    "case",
    ["unknown", "expired", "wrong purpose", "user no longer pending"],
)
def test_bad_tokens_get_the_generic_error(client, session, path, case):
    if case == "unknown":
        token = "not-a-token"
    elif case == "expired":
        _, token = _pending(session, ttl=timedelta(seconds=-1))
    elif case == "wrong purpose":
        _, token = _pending(session, purpose=ActionTokenPurpose.CONFIRM_EMAIL)
    else:
        _, token = _pending(session, status=UserStatus.REJECTED)

    response = client.post(path, json={"token": token, "decision": "accept"})

    assert (response.status_code, response.json()) == (400, INVALID_LINK)


def test_accepting_activates_the_user_and_emails_a_key_reveal_link(client, session, fake_smtp):
    _, token = _pending(session)

    response = client.post("/api/reviews/decision", json={"token": token, "decision": "accept"})

    assert response.status_code == 200
    user = _user(session)
    assert user.status == UserStatus.ACTIVE
    assert user.approved_at is not None
    [message] = _sent(fake_smtp)
    assert message["To"] == "ada@example.com"
    link = next(line for line in message.get_content().splitlines() if "token=" in line)
    assert link.startswith("https://radar.example.com/reveal-key?token=")
    reveal = session.exec(
        select(ActionToken).where(ActionToken.purpose == ActionTokenPurpose.REVEAL_KEY)
    ).one()
    assert reveal.user_id == user.id
    assert parse_qs(urlparse(link).query)["token"][0] not in reveal.token_hash
    # The key itself is created by the reveal page (FEAT-041), never here.
    assert session.exec(select(ApiKey)).all() == []


def test_refusing_rejects_the_user_and_emails_a_short_notice(client, session, fake_smtp):
    _, token = _pending(session)

    response = client.post("/api/reviews/decision", json={"token": token, "decision": "refuse"})

    assert response.status_code == 200
    assert _user(session).status == UserStatus.REJECTED
    [message] = _sent(fake_smtp)
    assert message["To"] == "ada@example.com"
    assert "http" not in message.get_content()
    assert (
        session.exec(
            select(ActionToken).where(ActionToken.purpose == ActionTokenPurpose.REVEAL_KEY)
        ).all()
        == []
    )


def test_a_review_link_decides_once(client, session):
    _, token = _pending(session)
    client.post("/api/reviews/decision", json={"token": token, "decision": "refuse"})

    response = client.post("/api/reviews/decision", json={"token": token, "decision": "accept"})

    assert (response.status_code, response.json()) == (400, INVALID_LINK)
    assert _user(session).status == UserStatus.REJECTED


def test_an_unknown_decision_is_refused(client, session):
    _, token = _pending(session)

    response = client.post("/api/reviews/decision", json={"token": token, "decision": "maybe"})

    assert response.status_code == 422
    assert _user(session).status == UserStatus.PENDING_APPROVAL


def test_a_failed_email_rolls_back_the_decision(client, session, monkeypatch):
    _, token = _pending(session)

    def refuse(*args, **kwargs):
        raise ConnectionRefusedError("down")

    monkeypatch.setattr("smtplib.SMTP", refuse)

    response = client.post("/api/reviews/decision", json={"token": token, "decision": "accept"})

    assert response.status_code == 503
    assert _user(session).status == UserStatus.PENDING_APPROVAL
    assert session.exec(select(ActionToken)).one().used_at is None
