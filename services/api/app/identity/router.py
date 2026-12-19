"""Login routes.

    POST   /auth/magic-link              ask for a link. Always 202.
    POST   /auth/session                 trade the mailed token for a session token
    DELETE /auth/session                 sign out
    POST   /auth/invites/lookup          what an invited partner is choosing between
    POST   /auth/invites/accept          join that list, or stay with their own

Mailed tokens (login and invite) always travel in a request body, never the path,
so uvicorn's access log never records a live one.

The session token arrives on every owner route as `X-Session-Token`. It is not a
cookie here: the browser never reaches this service, so the web app holds the
cookie and forwards the header, the same split the guest id uses (D31).
"""

from fastapi import APIRouter, Depends, Header, status
from sqlalchemy import exists, select
from sqlalchemy.orm import Session as DbSession

from app.db import get_session
from app.identity.partners import accept_invite, preview_invite
from app.identity.schemas import (
    AcceptInviteRequest,
    InviteLookupRequest,
    InvitePreview,
    MagicLinkRequest,
    SessionRequest,
    SessionView,
)
from app.identity.service import consume_magic_link, request_magic_link, revoke_session
from app.registry.models import Registry

router = APIRouter(prefix="/api/v1/auth", tags=["identity"])

# No `from __future__ import annotations` in this module: with postponed
# annotations FastAPI resolves `-> None` to `NoneType`, which it then treats as a
# response model and refuses on a 204.

SESSION_TOKEN = Header(
    default=None,
    alias="X-Session-Token",
    description="Session token, held by the web app as an HttpOnly cookie",
)
# Trusted only because the API is private and key-gated (D67, D70), as for guest writes.
CLIENT_IP = Header(None, alias="X-Client-IP", description="Visitor IP relayed by the web app")


@router.post("/magic-link", status_code=status.HTTP_202_ACCEPTED)
def magic_link(
    body: MagicLinkRequest,
    client_ip: str | None = CLIENT_IP,
    session: DbSession = Depends(get_session),
) -> dict[str, bool]:
    """202 for every syntactically valid address.

    Whether the address has an account, and whether the mail server accepted the
    message, are both invisible from out here. Answering anything else turns this
    endpoint into a way to ask "is this person a customer".
    """
    request_magic_link(session, email=body.email, client_ip=client_ip)
    return {"sent": True}


@router.post("/session", response_model=SessionView, status_code=status.HTTP_201_CREATED)
def create_session(
    body: SessionRequest,
    session: DbSession = Depends(get_session),
) -> SessionView:
    couple, token = consume_magic_link(session, token=body.token)
    has_registry = session.execute(
        select(exists().where(Registry.couple_id == couple.id))
    ).scalar_one()
    return SessionView(
        session_token=token,
        couple_id=str(couple.id),
        has_registry=has_registry,
    )


@router.delete("/session", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(
    session_token: str | None = SESSION_TOKEN,
    session: DbSession = Depends(get_session),
) -> None:
    revoke_session(session, token=session_token)


@router.post("/invites/lookup", response_model=InvitePreview)
def read_invite(
    body: InviteLookupRequest, session: DbSession = Depends(get_session)
) -> InvitePreview:
    return preview_invite(session, token=body.token)


@router.post(
    "/invites/accept",
    response_model=SessionView,
    status_code=status.HTTP_201_CREATED,
)
def accept_partner_invite(
    body: AcceptInviteRequest,
    session: DbSession = Depends(get_session),
) -> SessionView:
    couple, session_token = accept_invite(session, token=body.token, keep=body.keep)
    has_registry = session.execute(
        select(exists().where(Registry.couple_id == couple.id))
    ).scalar_one()
    return SessionView(
        session_token=session_token,
        couple_id=str(couple.id),
        has_registry=has_registry,
    )
