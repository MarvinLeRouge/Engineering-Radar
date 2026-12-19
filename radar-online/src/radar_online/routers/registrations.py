"""Registration request and email confirmation (FEAT-039, design section 5.1).

Anti-enumeration: a filled honeypot, an email address already in use and a recipient over
its email quota all get the same 202 answer as a real request, and nothing is sent.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from radar_online.accounts import AccountCreationError, validate_details
from radar_online.config import (
    MissingSmtpConfigError,
    get_admin_email,
    get_public_url,
    get_smtp_settings,
)
from radar_online.dependencies import get_db_session
from radar_online.email import EmailDeliveryError, send_email
from radar_online.email_templates import confirm_email, review_request
from radar_online.models import ActionToken, ActionTokenPurpose, User, UserStatus
from radar_online.rate_limit import SlidingWindowLimiter
from radar_online.registration import (
    CONFIRM_EMAIL_TTL,
    REVIEW_REQUEST_TTL,
    consume_token,
    issue_token,
)

REGISTRATIONS_PER_HOUR = 5
# Keyed on the client IP, which uvicorn reads from Traefik's X-Forwarded-For.
ip_limiter = SlidingWindowLimiter(limit=REGISTRATIONS_PER_HOUR, window_seconds=3600)
# At most one confirmation email per hour to any address, whoever asks for it.
recipient_limiter = SlidingWindowLimiter(limit=1, window_seconds=3600)

ACCEPTED_DETAIL = "Check your email to confirm the request."
CONFIRMED_DETAIL = "Email address confirmed: your request now waits for review."
INVALID_LINK_DETAIL = "This link is invalid, expired or already used."
UNAVAILABLE_DETAIL = "The email could not be sent, try again later."

router = APIRouter(prefix="/registrations", tags=["registrations"])


class RegistrationRequest(BaseModel):
    """What the /register form sends; `website` is a honeypot humans never see."""

    email: str = Field(max_length=254)
    display_name: str = Field(max_length=100)
    slug: str = Field(max_length=64)
    message: str | None = Field(default=None, max_length=1000)
    website: str = Field(default="", max_length=200)


class TokenBody(BaseModel):
    """A token from an emailed link, sent in the body so it never appears in access logs."""

    token: str


class Detail(BaseModel):
    """A message for the person who sent the request."""

    detail: str


def invalid_link() -> HTTPException:
    """The one answer to any unknown, expired, used or misdirected token."""
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=INVALID_LINK_DETAIL)


@contextmanager
def email_or_unavailable() -> Iterator[None]:
    """Turn a missing email setting or a failed send into a 503; the uncommitted session
    is then rolled back, so nothing is stored for an email that never left."""
    try:
        yield
    except (EmailDeliveryError, MissingSmtpConfigError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=UNAVAILABLE_DETAIL
        ) from exc


@router.post(
    "",
    response_model=Detail,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        409: {"description": "The slug is taken"},
        422: {"description": "Invalid email, display name, slug or message"},
        429: {"description": f"More than {REGISTRATIONS_PER_HOUR} requests in the last hour"},
        503: {"description": "The confirmation email could not be sent"},
    },
)
def request_registration(
    body: RegistrationRequest,
    request: Request,
    session: Annotated[Session, Depends(get_db_session)],
) -> Detail:
    """Create a PENDING_EMAIL user and email them a confirmation link (valid 48 hours)."""
    _check_ip_limit(request)
    accepted = Detail(detail=ACCEPTED_DETAIL)
    if body.website:
        return accepted
    email, display_name, message = _clean_details(body)

    user = session.exec(select(User).where(User.email == email)).first()
    if user is not None and not _replaceable(session, user):
        return accepted
    _free_slug(session, body.slug, user)
    if recipient_limiter.hit(email) is not None:
        return accepted

    user = user or User(email=email, display_name=display_name, slug=body.slug)
    user.display_name, user.slug, user.message = display_name, body.slug, message
    session.add(user)
    try:
        session.flush()
    except IntegrityError:
        # A concurrent request took the email or the slug first.
        session.rollback()
        return accepted
    token = issue_token(session, user, ActionTokenPurpose.CONFIRM_EMAIL, CONFIRM_EMAIL_TTL)
    with email_or_unavailable():
        link = f"{get_public_url()}/confirm-email?token={token}"
        send_email(get_smtp_settings(), email, confirm_email(display_name, link))
    session.commit()
    return accepted


def _check_ip_limit(request: Request) -> None:
    retry_after = ip_limiter.hit(request.client.host if request.client else "unknown")
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"registration limit reached: {REGISTRATIONS_PER_HOUR} per hour",
            headers={"Retry-After": str(retry_after)},
        )


def _clean_details(body: RegistrationRequest) -> tuple[str, str, str | None]:
    """(email, display name, message) normalized and validated, or a 422."""
    email = body.email.strip().lower()
    display_name = body.display_name.strip()
    # One line: the message lands in the admin's email, where line breaks could fake a link.
    message = " ".join((body.message or "").split()) or None
    try:
        validate_details(email, display_name, body.slug)
    except AccountCreationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    if message is not None and not message.isprintable():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Invalid message"
        )
    return email, display_name, message


def _free_slug(session: Session, slug: str, user: User | None) -> None:
    """Make the slug available to `user`, or raise a 409 when someone else holds it."""
    slug_owner = session.exec(select(User).where(User.slug == slug)).first()
    if slug_owner is None or slug_owner is user:
        return
    if not _replaceable(session, slug_owner):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This slug is taken")
    # An unconfirmed request whose links expired holds its slug no longer.
    session.delete(slug_owner)
    session.flush()


def _replaceable(session: Session, user: User) -> bool:
    """An unconfirmed request whose confirmation links have all expired may be made again."""
    if user.status != UserStatus.PENDING_EMAIL:
        return False
    live_link = session.exec(
        select(ActionToken).where(
            ActionToken.user_id == user.id,
            ActionToken.purpose == ActionTokenPurpose.CONFIRM_EMAIL,
            col(ActionToken.used_at).is_(None),
            col(ActionToken.expires_at) > datetime.now(UTC),
        )
    ).first()
    return live_link is None


@router.post(
    "/confirm",
    response_model=Detail,
    responses={
        400: {"description": "Invalid, expired or already used link"},
        503: {"description": "The admin notification could not be sent"},
    },
)
def confirm_registration(
    body: TokenBody, session: Annotated[Session, Depends(get_db_session)]
) -> Detail:
    """Confirm the email address: the user waits for review and the admin is emailed a
    review link (valid 7 days)."""
    user = consume_token(session, body.token, ActionTokenPurpose.CONFIRM_EMAIL)
    if user is None or user.status != UserStatus.PENDING_EMAIL:
        session.rollback()
        raise invalid_link()
    user.status = UserStatus.PENDING_APPROVAL
    session.add(user)
    token = issue_token(session, user, ActionTokenPurpose.REVIEW_REQUEST, REVIEW_REQUEST_TTL)
    with email_or_unavailable():
        link = f"{get_public_url()}/review?token={token}"
        content = review_request(user.display_name, user.email, user.slug, user.message, link)
        send_email(get_smtp_settings(), get_admin_email(), content)
    session.commit()
    return Detail(detail=CONFIRMED_DETAIL)
