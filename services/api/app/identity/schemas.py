"""Request and response models for the login stub."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field
from pydantic.alias_generators import to_camel

WireModel = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class MagicLinkRequest(BaseModel):
    model_config = WireModel

    email: EmailStr


class SessionRequest(BaseModel):
    model_config = WireModel

    token: str = Field(min_length=16, max_length=200)


class SessionView(BaseModel):
    """What the web app needs after a successful login.

    Carries the session token in the body rather than a `Set-Cookie`: the cookie
    belongs to the web origin, and the web app sets it (D31). Nothing about the
    couple beyond the id - the editor reads the registry for anything else.
    """

    model_config = WireModel

    session_token: str
    couple_id: str
    #: False right after a first login, which is what sends the browser to the
    #: create wizard instead of the editor.
    has_registry: bool


class InvitePartnerRequest(BaseModel):
    model_config = WireModel

    email: EmailStr


class InviteLookupRequest(BaseModel):
    model_config = WireModel

    token: str = Field(min_length=1, max_length=200)


class AcceptInviteRequest(InviteLookupRequest):
    keep: Literal["theirs", "mine"]


class MemberView(BaseModel):
    model_config = WireModel

    id: UUID
    email: str
    role: Literal["owner", "partner"]
    joined_at: datetime
    is_you: bool


class PendingInviteView(BaseModel):
    model_config = WireModel

    email: str
    created_at: datetime


class PartnersView(BaseModel):
    model_config = WireModel

    members: list[MemberView]
    invite: PendingInviteView | None


class ListSummary(BaseModel):
    model_config = WireModel

    names: str
    item_count: int
    published: bool


class InvitePreview(BaseModel):
    """What the invited person sees before choosing a list.

    `item_count` and `published` describe the inviter's list. `existing_list`
    is the invitee's own list, when they already have one.
    """

    model_config = WireModel

    inviter_names: str
    registry_title: str
    email: str
    item_count: int
    published: bool
    existing_list: ListSummary | None
