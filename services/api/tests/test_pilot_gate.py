"""Pilot allowlist and mail send caps (D69), still a 202 for every valid address (D43)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.identity.models import Couple, CoupleInvite, LoginToken, MailSend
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


def _ask(client: TestClient, email: str) -> None:
    response = client.post(f"{AUTH}/magic-link", json={"email": email})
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

    _ask(client, "friend@example.com")

    assert logins == ["friend@example.com"]
    assert _count(session, LoginToken, LoginToken.email == "friend@example.com") == 1


def test_a_stranger_gets_the_same_202_and_nothing_else(
    client: TestClient, session: Session, logins: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _configure(monkeypatch, signup_allowlist="friend@example.com")

    _ask(client, "stranger@example.com")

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
