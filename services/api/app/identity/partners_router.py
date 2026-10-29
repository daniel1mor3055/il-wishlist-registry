"""Who may edit this couple's list.

    GET    /me/partners                 members and the open invite
    POST   /me/partners/invite          mail an invite, while there is no partner
    POST   /me/partners/invite/resend   new token, same address
    DELETE /me/partners/invite          cancel the open invite
    DELETE /me/partners/{member_id}     owner removes the partner
    POST   /me/partners/leave           partner leaves

The couple comes from the session. A member id that is not on this couple is the
same 404 as a made-up one (D44).
"""

from uuid import UUID

from fastapi import APIRouter, status

from app.deps import CurrentActor, DbSessionDep
from app.identity.partners import (
    cancel_invite,
    invite_partner,
    leave_couple,
    list_partners,
    remove_partner,
    resend_invite,
)
from app.identity.schemas import InvitePartnerRequest, PartnersView

router = APIRouter(prefix="/api/v1/me", tags=["identity"])


@router.get("/partners", response_model=PartnersView)
def read_partners(actor: CurrentActor, session: DbSessionDep) -> PartnersView:
    return list_partners(session, actor=actor)


@router.post(
    "/partners/invite",
    response_model=PartnersView,
    status_code=status.HTTP_201_CREATED,
)
def create_invite(
    body: InvitePartnerRequest, actor: CurrentActor, session: DbSessionDep
) -> PartnersView:
    return invite_partner(session, actor=actor, email=body.email)


@router.post("/partners/invite/resend", response_model=PartnersView)
def resend(actor: CurrentActor, session: DbSessionDep) -> PartnersView:
    return resend_invite(session, actor=actor)


@router.delete("/partners/invite", response_model=PartnersView)
def cancel(actor: CurrentActor, session: DbSessionDep) -> PartnersView:
    return cancel_invite(session, actor=actor)


@router.post("/partners/leave", status_code=status.HTTP_204_NO_CONTENT)
def leave(actor: CurrentActor, session: DbSessionDep) -> None:
    leave_couple(session, actor=actor)


@router.delete("/partners/{member_id}", response_model=PartnersView)
def remove(member_id: UUID, actor: CurrentActor, session: DbSessionDep) -> PartnersView:
    return remove_partner(session, actor=actor, member_id=member_id)
