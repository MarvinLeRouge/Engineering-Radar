"""Admin review of a confirmed registration (FEAT-040, design section 5.1 step 3).

The review token travels in request bodies, never in a path, so it stays out of the
Traefik access logs. Looking a request up leaves the token usable; deciding consumes it.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlmodel import Session

from radar_online.config import get_public_url, get_smtp_settings
from radar_online.dependencies import get_db_session
from radar_online.email import send_email
from radar_online.email_templates import key_reveal, refusal
from radar_online.models import ActionTokenPurpose, UserStatus
from radar_online.registration import REVEAL_KEY_TTL, consume_token, find_token_user, issue_token
from radar_online.routers.registrations import (
    Detail,
    TokenBody,
    email_or_unavailable,
    invalid_link,
)

ACCEPTED_DETAIL = "Request accepted: the user was emailed a link to their API key."
REFUSED_DETAIL = "Request refused: the user was emailed a short notice."

router = APIRouter(prefix="/reviews", tags=["reviews"])

_INVALID_LINK_RESPONSE: dict[int | str, dict[str, Any]] = {
    400: {"description": "Invalid, expired or already used link"}
}


class ReviewRequest(BaseModel):
    """A confirmed registration waiting for the admin's decision."""

    display_name: str
    email: str
    slug: str
    message: str | None
    created_at: datetime


class DecisionBody(TokenBody):
    """The admin's decision on the request the token points to."""

    decision: Literal["accept", "refuse"]


@router.post("/lookup", response_model=ReviewRequest, responses=_INVALID_LINK_RESPONSE)
def lookup_review(
    body: TokenBody, session: Annotated[Session, Depends(get_db_session)]
) -> ReviewRequest:
    """Show the request a review link is about, without using the link."""
    user = find_token_user(session, body.token, ActionTokenPurpose.REVIEW_REQUEST)
    if user is None or user.status != UserStatus.PENDING_APPROVAL:
        raise invalid_link()
    return ReviewRequest.model_validate(user, from_attributes=True)


@router.post(
    "/decision",
    response_model=Detail,
    responses={
        **_INVALID_LINK_RESPONSE,
        503: {"description": "The email to the user could not be sent"},
    },
)
def decide_review(
    body: DecisionBody, session: Annotated[Session, Depends(get_db_session)]
) -> Detail:
    """Accept (user ACTIVE, emailed a key reveal link valid 24 hours) or refuse (user
    REJECTED, emailed a short notice). The link works once; the key itself is only
    created when the user opens the reveal link."""
    user = consume_token(session, body.token, ActionTokenPurpose.REVIEW_REQUEST)
    if user is None or user.status != UserStatus.PENDING_APPROVAL:
        session.rollback()
        raise invalid_link()
    with email_or_unavailable():
        if body.decision == "accept":
            user.status, user.approved_at = UserStatus.ACTIVE, datetime.now(UTC)
            token = issue_token(session, user, ActionTokenPurpose.REVEAL_KEY, REVEAL_KEY_TTL)
            link = f"{get_public_url()}/reveal-key?token={token}"
            content, detail = key_reveal(user.display_name, link), ACCEPTED_DETAIL
        else:
            user.status = UserStatus.REJECTED
            content, detail = refusal(user.display_name), REFUSED_DETAIL
        session.add(user)
        send_email(get_smtp_settings(), user.email, content)
    session.commit()
    return Detail(detail=detail)
