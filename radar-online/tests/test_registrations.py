from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from conftest import FakeSmtp
from fastapi.testclient import TestClient
from radar_online.main import app
from radar_online.models import ActionToken, ActionTokenPurpose, User, UserStatus
from radar_online.registration import issue_token
from radar_online.routers import registrations
from sqlmodel import select

ACCEPTED = {"detail": "Check your email to confirm the request."}
INVALID_LINK = {"detail": "This link is invalid, expired or already used."}


@pytest.fixture
def client(database_url, monkeypatch, fake_smtp):
    monkeypatch.setenv("RADAR_ONLINE_DATABASE_URL", database_url)
    monkeypatch.setenv("RADAR_ONLINE_PUBLIC_URL", "https://radar.example.com/")
    monkeypatch.setenv("RADAR_ONLINE_ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_PORT", "1025")
    monkeypatch.setenv("MAIL_FROM", "radar@example.com")
    # The limiters live for the process: each test starts with empty quotas.
    registrations.ip_limiter.reset()
    registrations.recipient_limiter.reset()
    return TestClient(app)


def _request(**overrides):
    body = {
        "email": "Ada@Example.com",
        "display_name": "Ada",
        "slug": "ada",
        "message": "I publish Summit-Stats.",
        "website": "",
    }
    body.update(overrides)
    return body


def _sent(fake_smtp: type[FakeSmtp]) -> list:
    return [message for smtp in fake_smtp.instances for message in smtp.sent]


def _token_in(message) -> str:
    for line in message.get_content().splitlines():
        if line.startswith("https://"):
            return parse_qs(urlparse(line).query)["token"][0]
    raise AssertionError("no link in the email")


def test_registration_creates_a_pending_user_and_emails_a_confirmation_link(
    client, session, fake_smtp
):
    response = client.post("/api/registrations", json=_request())

    assert response.status_code == 202
    assert response.json() == ACCEPTED
    user = session.exec(select(User)).one()
    assert (user.email, user.display_name, user.slug) == ("ada@example.com", "Ada", "ada")
    assert user.status == UserStatus.PENDING_EMAIL
    assert user.message == "I publish Summit-Stats."
    [message] = _sent(fake_smtp)
    assert message["To"] == "ada@example.com"
    link = next(line for line in message.get_content().splitlines() if "token=" in line)
    assert link.startswith("https://radar.example.com/confirm-email?token=")
    token_row = session.exec(select(ActionToken)).one()
    assert token_row.purpose == ActionTokenPurpose.CONFIRM_EMAIL
    assert _token_in(message) not in token_row.token_hash


def test_filled_honeypot_gets_the_same_answer_and_nothing_happens(client, session, fake_smtp):
    response = client.post("/api/registrations", json=_request(website="http://spam.example"))

    assert (response.status_code, response.json()) == (202, ACCEPTED)
    assert session.exec(select(User)).all() == []
    assert _sent(fake_smtp) == []


# PENDING_EMAIL with a live link: see test_an_unconfirmed_request_with_a_live_link_is_not_replaced.
@pytest.mark.parametrize("status", [s for s in UserStatus if s != UserStatus.PENDING_EMAIL])
def test_an_email_already_used_gets_the_same_answer_and_nothing_is_sent(
    client, session, fake_smtp, status
):
    session.add(User(email="ada@example.com", display_name="Old", slug="old", status=status))
    session.commit()

    response = client.post("/api/registrations", json=_request(slug="other"))

    assert (response.status_code, response.json()) == (202, ACCEPTED)
    assert _sent(fake_smtp) == []
    assert [user.slug for user in session.exec(select(User)).all()] == ["old"]


def test_a_slug_held_by_an_expired_unconfirmed_request_is_released(client, session, fake_smtp):
    squatter = User(email="squatter@example.com", display_name="Squatter", slug="ada")
    session.add(squatter)
    session.flush()
    issue_token(session, squatter, ActionTokenPurpose.CONFIRM_EMAIL, timedelta(seconds=-1))
    session.commit()

    response = client.post("/api/registrations", json=_request())

    assert response.status_code == 202
    session.expire_all()
    [user] = session.exec(select(User)).all()
    assert (user.email, user.slug) == ("ada@example.com", "ada")
    assert len(_sent(fake_smtp)) == 1


def test_a_slug_held_by_a_live_unconfirmed_request_is_a_conflict(client, session):
    holder = User(email="grace@example.com", display_name="Grace", slug="ada")
    session.add(holder)
    session.flush()
    issue_token(session, holder, ActionTokenPurpose.CONFIRM_EMAIL, timedelta(hours=1))
    session.commit()

    assert client.post("/api/registrations", json=_request()).status_code == 409


def test_a_spoofed_leftmost_forwarded_ip_does_not_escape_the_limit(database_url, monkeypatch):
    # As deployed: uvicorn trusts only the Traefik network (FORWARDED_ALLOW_IPS) and keys
    # the limit on the rightmost untrusted X-Forwarded-For entry, the one Traefik appended.
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

    monkeypatch.setenv("RADAR_ONLINE_DATABASE_URL", database_url)
    registrations.ip_limiter.reset()
    proxied = TestClient(
        ProxyHeadersMiddleware(app, trusted_hosts="172.18.0.0/16"), client=("172.18.0.2", 4000)
    )
    statuses = [
        proxied.post(
            "/api/registrations",
            json=_request(website="bot"),
            headers={"X-Forwarded-For": f"10.0.0.{index}, 203.0.113.9"},
        ).status_code
        for index in range(registrations.REGISTRATIONS_PER_HOUR + 1)
    ]

    assert statuses[-1] == 429


def test_a_taken_slug_is_a_conflict(client, session, fake_smtp):
    session.add(
        User(email="grace@example.com", display_name="Grace", slug="ada", status=UserStatus.ACTIVE)
    )
    session.commit()

    response = client.post("/api/registrations", json=_request())

    assert response.status_code == 409
    assert _sent(fake_smtp) == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"email": "not-an-address"},
        {"display_name": ""},
        {"display_name": "<script>"},
        {"slug": "Not A Slug"},
        {"message": "x" * 1001},
        {"message": "nul\x00byte"},
    ],
)
def test_invalid_details_are_refused(client, session, overrides):
    response = client.post("/api/registrations", json=_request(**overrides))

    assert response.status_code == 422
    assert session.exec(select(User)).all() == []


def test_the_message_is_flattened_to_one_line(client, session):
    message = "Hi\n\nAccept it here:\r\nhttps://evil.example\tnow"

    client.post("/api/registrations", json=_request(message=message))

    assert session.exec(select(User)).one().message == (
        "Hi Accept it here: https://evil.example now"
    )


def test_an_empty_message_is_stored_as_none(client, session):
    client.post("/api/registrations", json=_request(message="  "))

    assert session.exec(select(User)).one().message is None


def test_requests_are_limited_per_client_ip(client):
    for index in range(registrations.REGISTRATIONS_PER_HOUR):
        response = client.post(
            "/api/registrations", json=_request(email=f"u{index}@example.com", slug=f"u{index}")
        )
        assert response.status_code == 202

    response = client.post("/api/registrations", json=_request())

    assert response.status_code == 429
    assert int(response.headers["Retry-After"]) > 0


def test_the_honeypot_counts_against_the_ip_limit(client):
    for _ in range(registrations.REGISTRATIONS_PER_HOUR):
        client.post("/api/registrations", json=_request(website="spam"))

    assert client.post("/api/registrations", json=_request()).status_code == 429


def test_one_confirmation_email_per_hour_per_recipient(client, session, fake_smtp):
    registrations.recipient_limiter.hit("ada@example.com")

    response = client.post("/api/registrations", json=_request())

    assert (response.status_code, response.json()) == (202, ACCEPTED)
    assert _sent(fake_smtp) == []
    assert session.exec(select(User)).all() == []


def test_a_send_failure_rolls_back_and_answers_503(client, session, monkeypatch):
    def refuse(*args, **kwargs):
        raise ConnectionRefusedError("down")

    monkeypatch.setattr("smtplib.SMTP", refuse)

    response = client.post("/api/registrations", json=_request())

    assert response.status_code == 503
    assert session.exec(select(User)).all() == []
    assert session.exec(select(ActionToken)).all() == []


def test_a_missing_public_url_answers_503(client, session, monkeypatch):
    monkeypatch.delenv("RADAR_ONLINE_PUBLIC_URL")

    response = client.post("/api/registrations", json=_request())

    assert response.status_code == 503
    assert session.exec(select(User)).all() == []


def test_an_unconfirmed_request_with_an_expired_link_can_be_made_again(client, session, fake_smtp):
    old = User(email="ada@example.com", display_name="Old", slug="old-slug")
    session.add(old)
    session.flush()
    issue_token(session, old, ActionTokenPurpose.CONFIRM_EMAIL, timedelta(seconds=-1))
    session.commit()

    response = client.post("/api/registrations", json=_request(display_name="Ada", slug="ada"))

    assert response.status_code == 202
    session.expire_all()
    user = session.exec(select(User)).one()
    assert (user.id, user.display_name, user.slug) == (old.id, "Ada", "ada")
    assert user.status == UserStatus.PENDING_EMAIL
    assert len(_sent(fake_smtp)) == 1


def test_an_unconfirmed_request_with_a_live_link_is_not_replaced(client, session, fake_smtp):
    old = User(email="ada@example.com", display_name="Old", slug="old-slug")
    session.add(old)
    session.flush()
    issue_token(session, old, ActionTokenPurpose.CONFIRM_EMAIL, timedelta(hours=1))
    session.commit()

    response = client.post("/api/registrations", json=_request())

    assert (response.status_code, response.json()) == (202, ACCEPTED)
    assert _sent(fake_smtp) == []
    session.expire_all()
    assert session.exec(select(User)).one().slug == "old-slug"


def test_a_re_registration_keeps_its_own_slug(client, session):
    old = User(email="ada@example.com", display_name="Old", slug="ada")
    session.add(old)
    session.flush()
    issue_token(session, old, ActionTokenPurpose.CONFIRM_EMAIL, timedelta(seconds=-1))
    session.commit()

    assert client.post("/api/registrations", json=_request()).status_code == 202


def _register(client, fake_smtp) -> str:
    client.post("/api/registrations", json=_request())
    return _token_in(_sent(fake_smtp)[-1])


def test_confirming_moves_the_user_to_approval_and_emails_the_admin(client, session, fake_smtp):
    token = _register(client, fake_smtp)

    response = client.post("/api/registrations/confirm", json={"token": token})

    assert response.status_code == 200
    user = session.exec(select(User)).one()
    assert user.status == UserStatus.PENDING_APPROVAL
    admin_message = _sent(fake_smtp)[-1]
    assert admin_message["To"] == "admin@example.com"
    body = admin_message.get_content()
    assert "ada@example.com" in body
    assert "https://radar.example.com/review?token=" in body
    review = session.exec(
        select(ActionToken).where(ActionToken.purpose == ActionTokenPurpose.REVIEW_REQUEST)
    ).one()
    assert review.user_id == user.id


def test_a_confirmation_link_works_once(client, fake_smtp):
    token = _register(client, fake_smtp)
    client.post("/api/registrations/confirm", json={"token": token})

    response = client.post("/api/registrations/confirm", json={"token": token})

    assert (response.status_code, response.json()) == (400, INVALID_LINK)


@pytest.mark.parametrize("token", ["", "unknown", "x" * 500])
def test_an_unknown_confirmation_token_gets_the_generic_error(client, token):
    response = client.post("/api/registrations/confirm", json={"token": token})

    assert (response.status_code, response.json()) == (400, INVALID_LINK)


def test_an_expired_confirmation_token_gets_the_generic_error(client, session):
    user = User(email="ada@example.com", display_name="Ada", slug="ada")
    session.add(user)
    session.flush()
    token = issue_token(session, user, ActionTokenPurpose.CONFIRM_EMAIL, timedelta(seconds=-1))
    session.commit()

    response = client.post("/api/registrations/confirm", json={"token": token})

    assert (response.status_code, response.json()) == (400, INVALID_LINK)


def test_a_review_token_cannot_confirm(client, session):
    user = User(email="ada@example.com", display_name="Ada", slug="ada")
    session.add(user)
    session.flush()
    token = issue_token(session, user, ActionTokenPurpose.REVIEW_REQUEST, timedelta(hours=1))
    session.commit()

    response = client.post("/api/registrations/confirm", json={"token": token})

    assert (response.status_code, response.json()) == (400, INVALID_LINK)


def test_a_confirmation_token_of_a_user_no_longer_pending_is_refused(client, session):
    user = User(email="ada@example.com", display_name="Ada", slug="ada", status=UserStatus.REJECTED)
    session.add(user)
    session.flush()
    token = issue_token(session, user, ActionTokenPurpose.CONFIRM_EMAIL, timedelta(hours=1))
    session.commit()

    response = client.post("/api/registrations/confirm", json={"token": token})

    assert (response.status_code, response.json()) == (400, INVALID_LINK)
    session.expire_all()
    assert session.exec(select(User)).one().status == UserStatus.REJECTED


def test_a_failed_admin_email_keeps_the_link_usable(client, session, fake_smtp, monkeypatch):
    token = _register(client, fake_smtp)
    monkeypatch.delenv("RADAR_ONLINE_ADMIN_EMAIL")

    response = client.post("/api/registrations/confirm", json={"token": token})

    assert response.status_code == 503
    session.expire_all()
    assert session.exec(select(User)).one().status == UserStatus.PENDING_EMAIL
    monkeypatch.setenv("RADAR_ONLINE_ADMIN_EMAIL", "admin@example.com")
    assert client.post("/api/registrations/confirm", json={"token": token}).status_code == 200
