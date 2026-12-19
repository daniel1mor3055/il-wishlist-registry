"""Pilot allowlist and mail send caps (D69), still a 202 for every valid address (D43).

The `public_client` tests cover PUBLIC_SIGNUP_ENABLED (D77, docs/public-registration.md).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.gifting.limits import hash_client_ip
from app.identity.models import Couple, CoupleInvite, LoginToken, MailSend
from app.identity.outbox import source_hash
from app.identity.prune import prune_stale_auth
from app.identity.service import request_magic_link
from tests.factories import make_couple, make_registry, sign_in

AUTH = "/api/v1/auth"
ME = "/api/v1/me"


@pytest.fixture(autouse=True)
def _empty_mail_log(session: Session) -> None:
    # The shared dev database holds committed sends; the test transaction rolls this back.
    session.execute(delete(MailSend))
    session.flush()


@pytest.fixture
def logins(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    box: list[str] = []

    def capture(*, to: str, link: str) -> bool:
        box.append(to)
        return True

    monkeypatch.setattr("app.identity.service.send_magic_link", capture)
    return box


@pytest.fixture
def invites(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    box: list[str] = []

    def capture(*, to: str, link: str, names: str) -> bool:
        box.append(to)
        return True

    monkeypatch.setattr("app.identity.partners.send_partner_invite", capture)
    return box


def _configure(monkeypatch: pytest.MonkeyPatch, **values: Any) -> None:
    settings = get_settings()
    for name, value in values.items():
        monkeypatch.setattr(settings, name, value)


@pytest.fixture
def public_client(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    _configure(
        monkeypatch,
        internal_api_key="k" * 32,
        signup_allowlist="friend@example.com",
        public_signup_enabled=True,
        mail_per_recipient_hourly=5,
        mail_per_recipient_daily=10,
        mail_per_source_hourly=10,
        mail_daily_cap=90,
        mail_daily_member_reserve=30,
    )
    client.headers["X-Internal-Key"] = get_settings().internal_api_key
    return client


def _ask(client: TestClient, email: str, source: str | None = None) -> None:
    headers = {"X-Client-IP": source} if source else {}
    response = client.post(f"{AUTH}/magic-link", json={"email": email}, headers=headers)
    assert response.status_code == 202
    assert response.json() == {"sent": True}


def _count(session: Session, model: type, *where: Any) -> int:
    stmt = select(func.count()).select_from(model)
    if where:
        stmt = stmt.where(*where)
    return int(session.scalar(stmt) or 0)


def _owner_headers(session: Session, email: str) -> tuple[Couple, dict[str, str]]:
    couple = make_couple(session, email=email)
    make_registry(session, couple=couple)
    return couple, {"X-Session-Token": sign_in(session, couple)}


def _invite_row(session: Session, email: str, **fields: Any) -> None:
    couple = make_couple(session)
    session.add(
        CoupleInvite(
            couple_id=couple.id,
            email=email,
            token_hash=uuid4().hex,
            expires_at=fields.pop("expires_at", datetime.now(UTC) + timedelta(days=1)),
            **fields,
        )
    )
    session.flush()


def _sent_at(session: Session, recipient: str, when: datetime) -> None:
    session.add(MailSend(kind="login", recipient=recipient, created_at=when))
    session.flush()


def test_an_allowlisted_address_is_mailed(
    client: TestClient, session: Session, logins: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _configure(monkeypatch, signup_allowlist="friend@example.com")

    _ask(client, "friend@example.com", "192.0.2.1")

    assert logins == ["friend@example.com"]
    assert session.scalars(select(MailSend.source_hash)).all() == [None]
    assert _count(session, LoginToken, LoginToken.email == "friend@example.com") == 1


def test_a_stranger_gets_the_same_202_and_nothing_else(
    client: TestClient, session: Session, logins: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _configure(monkeypatch, signup_allowlist="friend@example.com")

    _ask(client, "stranger@example.com", "192.0.2.1")

    assert logins == []
    assert _count(session, LoginToken, LoginToken.email == "stranger@example.com") == 0
    assert _count(session, MailSend, MailSend.recipient == "stranger@example.com") == 0


def test_an_existing_member_keeps_signing_in(
    client: TestClient, session: Session, logins: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _configure(monkeypatch, signup_allowlist="friend@example.com")
    make_couple(session, email="member@example.com")

    _ask(client, "member@example.com")

    assert logins == ["member@example.com"]


def test_an_open_invitee_may_sign_in(
    client: TestClient, session: Session, logins: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _configure(monkeypatch, signup_allowlist="friend@example.com")
    _invite_row(session, "invitee@example.com")

    _ask(client, "invitee@example.com")

    assert logins == ["invitee@example.com"]


def test_an_expired_or_cancelled_invite_is_not_a_pass(
    client: TestClient, session: Session, logins: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _configure(monkeypatch, signup_allowlist="friend@example.com")
    _invite_row(
        session, "lapsed@example.com", expires_at=datetime.now(UTC) - timedelta(minutes=1)
    )
    _invite_row(session, "lapsed@example.com", cancelled_at=datetime.now(UTC))

    _ask(client, "lapsed@example.com")

    assert logins == []
    assert _count(session, LoginToken, LoginToken.email == "lapsed@example.com") == 0


def test_allowlist_entries_ignore_case_and_spaces(
    client: TestClient, logins: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _configure(monkeypatch, signup_allowlist=" Friend@Example.com , ,")

    _ask(client, "friend@example.com")

    assert logins == ["friend@example.com"]


def test_the_hourly_cap_is_per_recipient(
    client: TestClient, session: Session, logins: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _configure(monkeypatch, mail_per_recipient_hourly=2)

    for _ in range(3):
        _ask(client, "busy@example.com")
    _ask(client, "calm@example.com")

    assert logins == ["busy@example.com", "busy@example.com", "calm@example.com"]
    assert _count(session, LoginToken, LoginToken.email == "busy@example.com") == 2


def test_the_daily_cap_spans_every_address(
    client: TestClient, logins: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _configure(monkeypatch, mail_daily_cap=2)

    _ask(client, "first@example.com")
    _ask(client, "second@example.com")
    _ask(client, "third@example.com")

    assert logins == ["first@example.com", "second@example.com"]


def test_sends_older_than_a_day_do_not_count(
    client: TestClient, session: Session, logins: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _configure(
        monkeypatch, mail_per_recipient_hourly=1, mail_per_recipient_daily=1, mail_daily_cap=1
    )
    _sent_at(session, "old@example.com", datetime.now(UTC) - timedelta(days=2))

    _ask(client, "old@example.com")

    assert logins == ["old@example.com"]


def test_an_invite_over_the_cap_is_429_and_creates_nothing(
    client: TestClient, session: Session, invites: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _configure(monkeypatch, mail_per_recipient_hourly=1)
    couple, headers = _owner_headers(session, "owner-capped@example.com")
    _sent_at(session, "partner-capped@example.com", datetime.now(UTC))

    response = client.post(
        f"{ME}/partners/invite", headers=headers, json={"email": "partner-capped@example.com"}
    )

    assert response.status_code == 429
    assert response.json() == {"detail": {"code": "mail_rate_limited"}}
    assert invites == []
    assert _count(session, CoupleInvite, CoupleInvite.couple_id == couple.id) == 0


def test_a_resend_over_the_cap_is_429_and_keeps_the_token(
    client: TestClient, session: Session, invites: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _configure(monkeypatch, mail_per_recipient_hourly=1)
    couple, headers = _owner_headers(session, "owner-resend@example.com")
    created = client.post(
        f"{ME}/partners/invite", headers=headers, json={"email": "partner-resend@example.com"}
    )
    assert created.status_code == 201
    before = session.scalar(
        select(CoupleInvite.token_hash).where(CoupleInvite.couple_id == couple.id)
    )

    response = client.post(f"{ME}/partners/invite/resend", headers=headers)

    assert response.status_code == 429
    assert response.json() == {"detail": {"code": "mail_rate_limited"}}
    assert invites == ["partner-resend@example.com"]
    after = session.scalar(
        select(CoupleInvite.token_hash).where(CoupleInvite.couple_id == couple.id)
    )
    assert after == before


def test_each_send_writes_one_row_of_its_kind(
    client: TestClient, session: Session, logins: list[str], invites: list[str]
) -> None:
    _ask(client, "login-row@example.com")
    _couple, headers = _owner_headers(session, "owner-row@example.com")
    created = client.post(
        f"{ME}/partners/invite", headers=headers, json={"email": "invite-row@example.com"}
    )
    assert created.status_code == 201

    rows = session.execute(
        select(MailSend.kind, MailSend.recipient).where(
            MailSend.recipient.in_(["login-row@example.com", "invite-row@example.com"])
        )
    ).all()
    assert sorted(tuple(row) for row in rows) == [
        ("invite", "invite-row@example.com"),
        ("login", "login-row@example.com"),
    ]


def test_public_mode_mails_a_stranger_with_a_source(
    public_client: TestClient, session: Session, logins: list[str]
) -> None:
    """D77: on, a stranger with a source is mailed a `public_signup` link."""
    _ask(public_client, "stranger@example.com", "192.0.2.1")

    assert logins == ["stranger@example.com"]
    token = session.scalar(select(LoginToken).where(LoginToken.email == "stranger@example.com"))
    assert token is not None and token.public_signup is True
    assert session.scalars(select(MailSend.source_hash)).all() == [source_hash("192.0.2.1")]


def test_a_missing_source_never_opens_public_signup(
    public_client: TestClient, session: Session, logins: list[str]
) -> None:
    """D77: without a parsable X-Client-IP a stranger is refused, never uncapped."""
    make_couple(session, email="member@example.com")
    _invite_row(session, "invitee@example.com")
    # Only X-Client-IP is a source; whatever else arrives is not read.
    public_client.headers["X-Forwarded-For"] = "192.0.2.1"
    public_client.headers["X-Real-IP"] = "192.0.2.1"
    for source in (None, "unknown", "192.0.2.1, 192.0.2.2", "192.0.2.300"):
        _ask(public_client, "outside@example.com", source)
    assert _count(session, LoginToken, LoginToken.email == "outside@example.com") == 0
    assert _count(session, MailSend) == 0

    known = ["friend@example.com", "member@example.com", "invitee@example.com"]
    for email in known:
        _ask(public_client, email)
    assert logins == known
    tokens = session.scalars(
        select(LoginToken.public_signup).where(LoginToken.email.in_(known))
    ).all()
    assert tokens == [False] * 3
    sources = session.scalars(select(MailSend.source_hash).where(MailSend.recipient.in_(known)))
    assert sources.all() == [None] * 3


def test_without_the_internal_key_no_source_is_trusted(
    public_client: TestClient,
    session: Session,
    logins: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D77: without INTERNAL_API_KEY no client source is trusted."""
    _configure(monkeypatch, internal_api_key="")

    _ask(public_client, "outside@example.com", "192.0.2.1")
    _ask(public_client, "friend@example.com", "192.0.2.1")

    assert logins == ["friend@example.com"]


def test_public_mode_still_caps_each_recipient(
    public_client: TestClient, logins: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """D77: D69's per-recipient caps still hold in public mode."""
    _configure(monkeypatch, mail_per_recipient_hourly=1)

    _ask(public_client, "first@example.com", "192.0.2.1")
    _ask(public_client, "FIRST@example.com", "192.0.2.2")

    assert logins == ["first@example.com"]


@pytest.mark.parametrize(
    ("first", "same", "other"),
    [
        ("192.0.2.1", "::ffff:192.0.2.1", "192.0.2.2"),
        ("2001:db8:1:2::1", "2001:db8:1:2::ffff", "2001:db8:1:3::1"),
    ],
)
def test_public_source_budget_spans_recipients_and_expires(
    public_client: TestClient,
    session: Session,
    logins: list[str],
    monkeypatch: pytest.MonkeyPatch,
    first: str,
    same: str,
    other: str,
) -> None:
    """D77: MAIL_PER_SOURCE_HOURLY spans recipients, IPv6 per /64, and prunes with mail_sends."""
    _configure(monkeypatch, mail_per_source_hourly=1)
    _ask(public_client, "first@example.com", first)
    _ask(public_client, "second@example.com", same)
    _ask(public_client, "other@example.com", other)
    assert logins == ["first@example.com", "other@example.com"]

    row = session.scalar(select(MailSend).where(MailSend.recipient == "first@example.com"))
    assert row is not None
    assert row.source_hash == source_hash(same)
    row.created_at = datetime.now(UTC) - timedelta(minutes=61)
    session.flush()
    _ask(public_client, "second@example.com", same)
    assert logins[-1] == "second@example.com"

    prune_stale_auth(session, now=datetime.now(UTC) + timedelta(days=3))
    assert _count(session, MailSend) == 0


def test_source_hash_is_keyed_and_distinct_from_the_guest_write_hash(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D77: the source hash is keyed by the internal key and domain-separated from D72's."""
    ip = "192.0.2.1"
    _configure(monkeypatch, internal_api_key="k" * 32)
    first = source_hash(ip)
    assert first is not None and len(first) == 64
    assert first != hash_client_ip(ip)
    assert source_hash("2001:db8:1:2::1") != hash_client_ip("2001:db8:1:2::1")
    _configure(monkeypatch, internal_api_key="j" * 32)
    assert source_hash(ip) != first


def test_public_signups_leave_the_member_reserve(
    public_client: TestClient,
    session: Session,
    logins: list[str],
    invites: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D77: public links stop at MAIL_DAILY_CAP minus MAIL_DAILY_MEMBER_RESERVE."""
    _configure(monkeypatch, mail_daily_cap=5, mail_daily_member_reserve=2)
    _, headers = _owner_headers(session, "member@example.com")

    for n in range(4):
        _ask(public_client, f"new{n}@example.com", f"192.0.2.{n + 1}")
    assert logins == ["new0@example.com", "new1@example.com", "new2@example.com"]

    _ask(public_client, "member@example.com", "192.0.2.9")
    invite = public_client.post(
        f"{ME}/partners/invite", headers=headers, json={"email": "partner@example.com"}
    )
    assert invite.status_code == 201
    assert invites == ["partner@example.com"]

    _ask(public_client, "friend@example.com")
    assert logins[-1] == "member@example.com"
    assert _count(session, MailSend) == 5
    assert _count(session, MailSend, MailSend.source_hash.is_(None)) == 2


def test_rollback_blocks_outstanding_public_links_but_keeps_members(
    public_client: TestClient, session: Session, logins: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """D77: switching off voids unspent public links; members keep signing in."""
    joined = request_magic_link(session, email="joined@example.com", client_ip="192.0.2.1")
    pending = request_magic_link(session, email="pending@example.com", client_ip="192.0.2.2")
    assert public_client.post(f"{AUTH}/session", json={"token": joined}).status_code == 201

    _configure(monkeypatch, public_signup_enabled=False)
    assert public_client.post(f"{AUTH}/session", json={"token": pending}).status_code == 401
    assert _count(session, Couple, Couple.email == "pending@example.com") == 0
    _ask(public_client, "pending@example.com", "192.0.2.2")
    _ask(public_client, "joined@example.com")
    _ask(public_client, "friend@example.com")
    assert logins == [
        "joined@example.com",
        "pending@example.com",
        "joined@example.com",
        "friend@example.com",
    ]
