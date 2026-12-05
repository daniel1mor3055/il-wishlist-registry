"""Invite one partner onto the couple's list, and take them off it (D65)."""

from __future__ import annotations

import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal
from urllib.parse import quote
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.config import get_settings
from app.identity.mail import send_partner_invite
from app.identity.models import INVITE_TTL_DAYS, Couple, CoupleInvite, CoupleMember
from app.identity.models import Session as LoginSession
from app.identity.outbox import may_send, record_send
from app.identity.schemas import (
    InvitePreview,
    ListSummary,
    MemberView,
    PartnersView,
    PendingInviteView,
)
from app.identity.service import (
    TOKEN_BYTES,
    Actor,
    AuthError,
    _hash,
    _member_by_email,
    _normalise,
    _open_session,
)
from app.registry.models import Registry, RegistryItem
from app.registry.partner_list import release_owned_list


def list_partners(session: DbSession, *, actor: Actor) -> PartnersView:
    return _view(session, actor)


def invite_partner(session: DbSession, *, actor: Actor, email: str) -> PartnersView:
    address = _normalise(email)
    members = _members(session, actor.couple.id)
    if any(member.email == address for member in members):
        raise AuthError("own_email", 422)
    if any(member.role == "partner" for member in members):
        raise AuthError("partner_exists", 409)
    _cancel_expired(session, actor.couple.id)
    if _open_invite(session, actor.couple.id) is not None:
        raise AuthError("invite_pending", 409)
    if not may_send(session, recipient=address):
        raise AuthError("mail_rate_limited", 429)

    token = secrets.token_urlsafe(TOKEN_BYTES)
    now = datetime.now(UTC)
    session.add(
        CoupleInvite(
            couple_id=actor.couple.id,
            email=address,
            token_hash=_hash(token),
            expires_at=now + timedelta(days=INVITE_TTL_DAYS),
            created_at=now,
        )
    )
    record_send(session, kind="invite", recipient=address)
    session.commit()
    send_partner_invite(
        to=address,
        link=_invite_link(token),
        names=_names(session, actor.couple),
    )
    return _view(session, actor)


def resend_invite(session: DbSession, *, actor: Actor) -> PartnersView:
    invite = _open_invite(session, actor.couple.id)
    if invite is None:
        raise AuthError("no_invite", 404)
    if not may_send(session, recipient=invite.email):
        raise AuthError("mail_rate_limited", 429)
    token = secrets.token_urlsafe(TOKEN_BYTES)
    invite.token_hash = _hash(token)
    invite.expires_at = datetime.now(UTC) + timedelta(days=INVITE_TTL_DAYS)
    record_send(session, kind="invite", recipient=invite.email)
    session.commit()
    send_partner_invite(
        to=invite.email,
        link=_invite_link(token),
        names=_names(session, actor.couple),
    )
    return _view(session, actor)


def cancel_invite(session: DbSession, *, actor: Actor) -> PartnersView:
    invite = _open_invite(session, actor.couple.id)
    if invite is None:
        raise AuthError("no_invite", 404)
    invite.cancelled_at = datetime.now(UTC)
    session.commit()
    return _view(session, actor)


def remove_partner(session: DbSession, *, actor: Actor, member_id: UUID) -> PartnersView:
    if _role(actor) != "owner":
        raise AuthError("not_owner", 403)
    member = session.scalar(
        select(CoupleMember).where(
            CoupleMember.id == member_id,
            CoupleMember.couple_id == actor.couple.id,
        )
    )
    if member is None:
        raise AuthError("not_found", 404)
    if member.role != "partner":
        raise AuthError("cannot_remove_owner", 409)
    _drop_member(session, member)
    session.commit()
    return _view(session, actor)


def leave_couple(session: DbSession, *, actor: Actor) -> None:
    if _role(actor) != "partner" or actor.member is None:
        raise AuthError("owner_cannot_leave", 409)
    _drop_member(session, actor.member)
    session.commit()


def preview_invite(session: DbSession, *, token: str) -> InvitePreview:
    invite = _require_invite(session, token, lock=False)
    couple = session.get(Couple, invite.couple_id)
    if couple is None:
        raise AuthError("invite_invalid", 404)
    names = _names(session, couple)
    item_count, published = _list_facts(session, couple.id)
    return InvitePreview(
        inviter_names=names,
        registry_title=names,
        email=invite.email,
        item_count=item_count,
        published=published,
        existing_list=_existing_list(session, invite),
    )


def accept_invite(session: DbSession, *, token: str, keep: str) -> tuple[Couple, str]:
    invite = _require_invite(session, token, lock=True)
    if keep == "mine":
        return _decline(session, invite)
    if _has_partner(session, invite.couple_id):
        raise AuthError("partner_exists", 409)
    existing = _member_by_email(session, invite.email)
    if existing is not None and existing.couple_id == invite.couple_id:
        raise AuthError("own_email", 422)

    _detach_email(session, email=invite.email, inviter_couple_id=invite.couple_id)
    now = datetime.now(UTC)
    partner = CoupleMember(
        couple_id=invite.couple_id,
        email=invite.email,
        role="partner",
        joined_at=now,
    )
    try:
        with session.begin_nested():
            session.add(partner)
            session.flush()
    except IntegrityError:
        raise AuthError("partner_exists", 409) from None

    invite.accepted_at = now
    couple = session.get(Couple, invite.couple_id)
    if couple is None:
        raise AuthError("invite_invalid", 404)
    token_out = _open_session(session, couple=couple, member=partner)
    session.commit()
    return couple, token_out


def _decline(session: DbSession, invite: CoupleInvite) -> tuple[Couple, str]:
    member = _member_by_email(session, invite.email)
    if member is None:
        raise AuthError("no_list", 422)
    couple = session.get(Couple, member.couple_id)
    if couple is None:
        raise AuthError("no_list", 422)
    invite.declined_at = datetime.now(UTC)
    token_out = _open_session(session, couple=couple, member=member)
    session.commit()
    return couple, token_out


def _detach_email(session: DbSession, *, email: str, inviter_couple_id: UUID) -> None:
    member = _member_by_email(session, email)
    if member is None or member.couple_id == inviter_couple_id:
        return
    old_couple_id = member.couple_id
    if member.role == "owner":
        kept = release_owned_list(session, old_couple_id)
        if kept:
            current = _member_by_email(session, email)
            if current is not None:
                _drop_member(session, current)
        else:
            _delete_couple(session, old_couple_id)
        return
    _drop_member(session, member)


def _drop_member(session: DbSession, member: CoupleMember) -> None:
    sessions = session.scalars(
        select(LoginSession).where(LoginSession.member_id == member.id)
    ).all()
    for row in sessions:
        session.delete(row)
    session.flush()
    couple = session.get(Couple, member.couple_id)
    if couple is not None and couple.email == member.email:
        couple.email = None
    session.delete(member)
    session.flush()


def _delete_couple(session: DbSession, couple_id: UUID) -> None:
    sessions = session.scalars(
        select(LoginSession).where(LoginSession.couple_id == couple_id)
    ).all()
    for row in sessions:
        session.delete(row)
    session.flush()
    invites = session.scalars(
        select(CoupleInvite).where(CoupleInvite.couple_id == couple_id)
    ).all()
    members = session.scalars(
        select(CoupleMember).where(CoupleMember.couple_id == couple_id)
    ).all()
    for row in (*invites, *members):
        session.delete(row)
    couple = session.get(Couple, couple_id)
    if couple is not None:
        session.delete(couple)
    session.flush()


def _view(session: DbSession, actor: Actor) -> PartnersView:
    invite = _open_invite(session, actor.couple.id)
    return PartnersView(
        members=[_member_view(actor, member) for member in _members(session, actor.couple.id)],
        invite=(
            None
            if invite is None
            else PendingInviteView(email=invite.email, created_at=invite.created_at)
        ),
    )


def _member_view(actor: Actor, member: CoupleMember) -> MemberView:
    role: Literal["owner", "partner"] = "owner" if member.role == "owner" else "partner"
    return MemberView(
        id=member.id,
        email=member.email,
        role=role,
        joined_at=member.joined_at,
        is_you=_is_you(actor, member),
    )


def _members(session: DbSession, couple_id: UUID) -> list[CoupleMember]:
    rows = session.scalars(
        select(CoupleMember).where(CoupleMember.couple_id == couple_id)
    ).all()
    return sorted(rows, key=lambda row: (row.role != "owner", row.joined_at))


def _open_invite(session: DbSession, couple_id: UUID) -> CoupleInvite | None:
    return session.scalar(
        select(CoupleInvite).where(
            CoupleInvite.couple_id == couple_id,
            CoupleInvite.accepted_at.is_(None),
            CoupleInvite.declined_at.is_(None),
            CoupleInvite.cancelled_at.is_(None),
        )
    )


def _cancel_expired(session: DbSession, couple_id: UUID) -> None:
    invite = _open_invite(session, couple_id)
    if invite is not None and invite.expires_at <= datetime.now(UTC):
        invite.cancelled_at = datetime.now(UTC)
        session.flush()


def _has_partner(session: DbSession, couple_id: UUID) -> bool:
    return any(member.role == "partner" for member in _members(session, couple_id))


def _role(actor: Actor) -> str:
    if actor.member is None:
        return "owner"
    return actor.member.role


def _is_you(actor: Actor, member: CoupleMember) -> bool:
    if actor.member is not None:
        return actor.member.id == member.id
    return member.role == "owner"


def _require_invite(session: DbSession, token: str, *, lock: bool) -> CoupleInvite:
    stmt = select(CoupleInvite).where(CoupleInvite.token_hash == _hash(token))
    if lock:
        stmt = stmt.with_for_update()
    row = session.scalar(stmt)
    if row is None or not hmac.compare_digest(row.token_hash, _hash(token)):
        raise AuthError("invite_invalid", 404)
    if row.accepted_at is not None or row.declined_at is not None or row.cancelled_at is not None:
        raise AuthError("invite_used", 410)
    if row.expires_at <= datetime.now(UTC):
        raise AuthError("invite_expired", 410)
    return row


def _names(session: DbSession, couple: Couple) -> str:
    names = session.scalar(select(Registry.couple_names).where(Registry.couple_id == couple.id))
    if isinstance(names, str) and names.strip():
        return names.strip()
    return couple.display_name


def _list_facts(session: DbSession, couple_id: UUID) -> tuple[int, bool]:
    registry = session.scalar(select(Registry).where(Registry.couple_id == couple_id))
    if registry is None:
        return 0, False
    return _item_count(session, registry.id), registry.published_at is not None


def _existing_list(session: DbSession, invite: CoupleInvite) -> ListSummary | None:
    member = _member_by_email(session, invite.email)
    if member is None or member.couple_id == invite.couple_id:
        return None
    registry = session.scalar(select(Registry).where(Registry.couple_id == member.couple_id))
    if registry is None:
        return None
    return ListSummary(
        names=registry.couple_names,
        item_count=_item_count(session, registry.id),
        published=registry.published_at is not None,
    )


def _item_count(session: DbSession, registry_id: UUID) -> int:
    count = session.scalar(
        select(func.count())
        .select_from(RegistryItem)
        .where(RegistryItem.registry_id == registry_id, RegistryItem.is_active.is_(True))
    )
    return int(count or 0)


def _invite_link(token: str) -> str:
    base = get_settings().web_base_url.rstrip("/")
    return f"{base}/editor/invite?token={quote(token)}"
