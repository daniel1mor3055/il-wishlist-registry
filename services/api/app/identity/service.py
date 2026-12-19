"""Asking for a link, following it, and holding a session.

Deliberately dull. The interesting property is what the rest of the API is
allowed to know: `load_session(token) -> Couple`, and nothing else. Every owner
route depends on that one function, so replacing this stub with a real identity
provider is a change here and nowhere else (D23).
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import quote

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.config import get_settings
from app.identity.mail import send_magic_link
from app.identity.models import (
    LOGIN_TOKEN_TTL_MINUTES,
    SESSION_TTL_DAYS,
    Couple,
    CoupleInvite,
    CoupleMember,
    LoginToken,
    Session,
)
from app.identity.outbox import may_send, record_send, source_hash

log = logging.getLogger(__name__)

#: 32 bytes of urandom, base64url. Guessing one is not a threat model.
TOKEN_BYTES = 32


class AuthError(Exception):
    """A login that cannot proceed, as a code the web turns into Hebrew."""

    def __init__(self, code: str, status_code: int) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _normalise(email: str) -> str:
    return email.strip().lower()


def request_magic_link(
    session: DbSession, *, email: str, client_ip: str | None = None
) -> str | None:
    """Mint and mail a one-time link. Returns the token, for tests only.

    The caller answers `202` regardless, so this must not raise on an unknown,
    refused, or capped address, or on a dead mail server (see `mail.py`).
    """
    address = _normalise(email)
    settings = get_settings()
    public_signup = not _pilot_eligible(session, address)
    if public_signup and not settings.public_signup_enabled:
        log.info("magic link suppressed: not allowed")
        return None
    public_source = source_hash(client_ip) if public_signup else None
    if public_signup and public_source is None:
        log.info("magic link suppressed: no client source")
        return None
    if not may_send(
        session, recipient=address, public_source=public_source, public_signup=public_signup
    ):
        log.info("magic link suppressed: rate limited")
        return None

    token = secrets.token_urlsafe(TOKEN_BYTES)

    session.add(
        LoginToken(
            email=address,
            token_hash=_hash(token),
            public_signup=public_signup,
            expires_at=datetime.now(UTC) + timedelta(minutes=LOGIN_TOKEN_TTL_MINUTES),
        )
    )
    record_send(session, kind="login", recipient=address, public_source=public_source)
    # Committed before the mail goes out. A link that arrives before its row is
    # visible is a link that does not work, and the commit releases the budget lock.
    session.commit()

    # Points at a route handler, not a page: following the link sets a cookie,
    # and only a handler may do that.
    base = settings.web_base_url.rstrip("/")
    send_magic_link(to=address, link=f"{base}/editor/session?token={quote(token)}")
    return token


def _pilot_eligible(session: DbSession, address: str) -> bool:
    """Pilot allowlist (D69): listed addresses, existing members, and open invitees.

    An empty allowlist opens sign-up only while public mode is off; in public mode
    an unknown address is a public sign-up, under its caps, whatever the list says.
    """
    settings = get_settings()
    allowlist = settings.signup_allowlist_set
    if (not allowlist and not settings.public_signup_enabled) or address in allowlist:
        return True
    if _member_by_email(session, address) is not None:
        return True
    open_invite = session.scalar(
        select(CoupleInvite.id)
        .where(
            CoupleInvite.email == address,
            CoupleInvite.accepted_at.is_(None),
            CoupleInvite.declined_at.is_(None),
            CoupleInvite.cancelled_at.is_(None),
            CoupleInvite.expires_at > datetime.now(UTC),
        )
        .limit(1)
    )
    return open_invite is not None


def consume_magic_link(session: DbSession, *, token: str) -> tuple[Couple, str]:
    """Trade a mailed token for a session token. Returns the couple and the token.

    The token row is claimed with a conditional update rather than a read then a
    write, so two taps on the same link - the mail client prefetching it and the
    human then clicking it, which is the common case, not an exotic one - cannot
    both mint a session.
    """
    row = session.execute(
        select(LoginToken).where(LoginToken.token_hash == _hash(token)).with_for_update()
    ).scalar_one_or_none()

    # Compared in constant time even though the lookup above was by hash: the
    # habit is what matters, and the cost is nothing.
    if row is None or not hmac.compare_digest(row.token_hash, _hash(token)):
        raise AuthError("link_invalid", 401)
    if row.used_at is not None:
        raise AuthError("link_used", 401)
    if row.expires_at <= datetime.now(UTC):
        raise AuthError("link_expired", 401)
    # Rollback is immediate: a public link minted before the switch went off stops working.
    if (
        row.public_signup
        and not get_settings().public_signup_enabled
        and not _pilot_eligible(session, row.email)
    ):
        raise AuthError("link_invalid", 401)

    row.used_at = datetime.now(UTC)
    couple, member = _couple_for(session, email=row.email)
    token_out = _open_session(session, couple=couple, member=member)
    session.commit()
    return couple, token_out


def _couple_for(session: DbSession, *, email: str) -> tuple[Couple, CoupleMember]:
    """The couple behind an address, created on first successful login.

    The address is a member row. `couples.email` stays the creator's address and
    is not the lookup. The display name is a placeholder until the create wizard
    asks for the real one; `registries.couple_names` is what a guest ever sees.
    """
    existing = _member_by_email(session, email)
    if existing is not None:
        couple = session.get(Couple, existing.couple_id)
        if couple is None:
            raise AuthError("not_signed_in", 401)
        return couple, existing

    couple = Couple(display_name=email.split("@")[0][:120], email=email)
    try:
        # Savepoint, not the whole transaction: a rollback here must not discard
        # the `used_at` stamp on the token that got us this far.
        with session.begin_nested():
            session.add(couple)
            session.flush()
            member = CoupleMember(
                couple_id=couple.id,
                email=email,
                role="owner",
                joined_at=datetime.now(UTC),
            )
            session.add(member)
            session.flush()
    except IntegrityError:
        # Two links for the same new address, followed at once.
        raced = _member_by_email(session, email)
        if raced is not None:
            found = session.get(Couple, raced.couple_id)
            if found is None:
                raise AuthError("not_signed_in", 401) from None
            return found, raced
        found = session.execute(select(Couple).where(Couple.email == email)).scalar_one()
        member = CoupleMember(
            couple_id=found.id,
            email=email,
            role="owner",
            joined_at=datetime.now(UTC),
        )
        session.add(member)
        session.flush()
        return found, member
    return couple, member


def _member_by_email(session: DbSession, email: str) -> CoupleMember | None:
    return session.execute(
        select(CoupleMember).where(CoupleMember.email == email)
    ).scalar_one_or_none()


def _open_session(
    session: DbSession, *, couple: Couple, member: CoupleMember | None = None
) -> str:
    token = secrets.token_urlsafe(TOKEN_BYTES)
    session.add(
        Session(
            couple_id=couple.id,
            member_id=None if member is None else member.id,
            token_hash=_hash(token),
            expires_at=datetime.now(UTC) + timedelta(days=SESSION_TTL_DAYS),
        )
    )
    session.flush()
    return token


@dataclass(frozen=True)
class Actor:
    couple: Couple
    member: CoupleMember | None


def _session_row(session: DbSession, token: str | None) -> Session:
    if not token:
        raise AuthError("not_signed_in", 401)

    row = session.execute(
        select(Session).where(Session.token_hash == _hash(token))
    ).scalar_one_or_none()
    if row is None or not hmac.compare_digest(row.token_hash, _hash(token)):
        raise AuthError("not_signed_in", 401)
    if row.revoked_at is not None or row.expires_at <= datetime.now(UTC):
        raise AuthError("session_expired", 401)
    return row


def _live_member(session: DbSession, row: Session) -> CoupleMember | None:
    """Null member_id is a legacy owner session. A named member must still be here."""
    if row.member_id is None:
        return None
    member = session.get(CoupleMember, row.member_id)
    if member is None or member.couple_id != row.couple_id:
        raise AuthError("not_signed_in", 401)
    return member


def load_actor(session: DbSession, *, token: str | None) -> Actor:
    row = _session_row(session, token)
    couple = session.get(Couple, row.couple_id)
    if couple is None:
        raise AuthError("not_signed_in", 401)
    return Actor(couple=couple, member=_live_member(session, row))


def load_session(session: DbSession, *, token: str | None) -> Couple:
    """The couple behind a session token, or `401`.

    Every owner route goes through here, and it writes nothing: an authenticated
    page load stays a read. An expired or revoked session is indistinguishable
    from a forged one, on purpose. A session that names a member is refused when
    that member is gone or no longer in this couple.
    """
    return load_actor(session, token=token).couple


def revoke_session(session: DbSession, *, token: str | None) -> None:
    """Sign out. Silent on an unknown token: the browser is discarding it anyway."""
    if not token:
        return
    row = session.execute(
        select(Session).where(Session.token_hash == _hash(token))
    ).scalar_one_or_none()
    if row is not None and row.revoked_at is None:
        row.revoked_at = datetime.now(UTC)
        session.commit()
