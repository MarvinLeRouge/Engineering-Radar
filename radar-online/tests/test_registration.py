from datetime import UTC, datetime, timedelta

from radar_core.db import get_engine
from radar_online.models import ActionToken, ActionTokenPurpose, User
from radar_online.registration import consume_token, find_token_user, issue_token
from radar_online.tokens import hash_secret
from sqlmodel import Session, select

CONFIRM = ActionTokenPurpose.CONFIRM_EMAIL


def _user(session: Session) -> User:
    user = User(email="ada@example.com", display_name="Ada", slug="ada")
    session.add(user)
    session.flush()
    return user


def test_issue_token_stores_only_the_hash(session):
    user = _user(session)

    token = issue_token(session, user, CONFIRM, timedelta(hours=48))

    row = session.exec(select(ActionToken)).one()
    assert row.token_hash == hash_secret(token)
    assert token not in row.token_hash
    assert (row.user_id, row.purpose, row.used_at) == (user.id, CONFIRM, None)
    expected_expiry = datetime.now(UTC) + timedelta(hours=48)
    assert abs(row.expires_at - expected_expiry) < timedelta(seconds=5)


def test_consume_token_returns_the_user_once(session):
    user = _user(session)
    token = issue_token(session, user, CONFIRM, timedelta(hours=1))

    assert consume_token(session, token, CONFIRM) == user
    assert consume_token(session, token, CONFIRM) is None
    assert session.exec(select(ActionToken)).one().used_at is not None


def test_consume_token_refuses_an_expired_token(session):
    user = _user(session)
    token = issue_token(session, user, CONFIRM, timedelta(seconds=-1))

    assert consume_token(session, token, CONFIRM) is None


def test_consume_token_refuses_another_purpose(session):
    user = _user(session)
    token = issue_token(session, user, CONFIRM, timedelta(hours=1))

    assert consume_token(session, token, ActionTokenPurpose.REVIEW_REQUEST) is None
    assert consume_token(session, token, CONFIRM) == user


def test_consume_token_refuses_an_unknown_token(session):
    _user(session)

    assert consume_token(session, "not-a-token", CONFIRM) is None


def test_consume_token_is_atomic_against_a_stale_read(session, database_url):
    user = _user(session)
    token = issue_token(session, user, CONFIRM, timedelta(hours=1))
    session.commit()
    engine = get_engine(database_url)
    with Session(engine) as late:
        # The late session saw the token unused before the other one consumed it.
        stale = late.exec(select(ActionToken)).one()
        assert stale.used_at is None
        assert consume_token(session, token, CONFIRM) is not None
        session.commit()

        assert consume_token(late, token, CONFIRM) is None
    engine.dispose()


def test_find_token_user_reads_without_consuming(session):
    user = _user(session)
    token = issue_token(session, user, CONFIRM, timedelta(hours=1))

    assert find_token_user(session, token, CONFIRM) == user
    assert find_token_user(session, token, ActionTokenPurpose.REVIEW_REQUEST) is None
    assert consume_token(session, token, CONFIRM) == user
    assert find_token_user(session, token, CONFIRM) is None


def test_find_token_user_refuses_an_expired_token(session):
    user = _user(session)
    token = issue_token(session, user, CONFIRM, timedelta(seconds=-1))

    assert find_token_user(session, token, CONFIRM) is None
