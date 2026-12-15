"""Single-use action tokens of the registration flow (FEAT-039, design section 5.1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from radar_core.db import persisted_id
from sqlalchemy import CursorResult, update
from sqlmodel import Session, col, select

from radar_online.models import ActionToken, ActionTokenPurpose, User
from radar_online.tokens import generate_secret, hash_secret

CONFIRM_EMAIL_TTL = timedelta(hours=48)
REVIEW_REQUEST_TTL = timedelta(days=7)
REVEAL_KEY_TTL = timedelta(hours=24)


def issue_token(session: Session, user: User, purpose: ActionTokenPurpose, ttl: timedelta) -> str:
    """Store a new token for `user` and return it in clear, once: only its hash is kept.

    The caller commits; the token is only usable once its transaction is committed.
    """
    token = generate_secret()
    session.add(
        ActionToken(
            user_id=persisted_id(user),
            purpose=purpose,
            token_hash=hash_secret(token),
            expires_at=datetime.now(UTC) + ttl,
        )
    )
    session.flush()
    return token


def _usable(token_hash: str, purpose: ActionTokenPurpose, now: datetime) -> list[Any]:
    return [
        col(ActionToken.token_hash) == token_hash,
        col(ActionToken.purpose) == purpose,
        col(ActionToken.used_at).is_(None),
        col(ActionToken.expires_at) > now,
    ]


def find_token_user(session: Session, token: str, purpose: ActionTokenPurpose) -> User | None:
    """Return the user of a usable token without consuming it (pages showing what the
    token's action is about), or None."""
    return session.exec(
        select(User)
        .join(ActionToken)
        .where(*_usable(hash_secret(token), purpose, datetime.now(UTC)))
    ).first()


def consume_token(session: Session, token: str, purpose: ActionTokenPurpose) -> User | None:
    """Mark the token used and return its user, or None if it is unknown, of another
    purpose, expired or already used.

    One conditional UPDATE, so two concurrent requests can never both consume it. The
    caller commits, or rolls back to make the token usable again.
    """
    now = datetime.now(UTC)
    token_hash = hash_secret(token)
    result = session.exec(
        update(ActionToken).where(*_usable(token_hash, purpose, now)).values(used_at=now)
    )
    if not isinstance(result, CursorResult) or result.rowcount != 1:
        return None
    return session.exec(
        select(User).join(ActionToken).where(ActionToken.token_hash == token_hash)
    ).one()
