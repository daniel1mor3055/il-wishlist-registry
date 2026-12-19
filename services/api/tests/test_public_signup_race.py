"""Concurrent public sign-ups must not overshoot the source cap or the public share (D77).

Commits for real, like the other race files: the `session` fixture hands every
caller one connection, so it cannot overlap two transactions on the budget lock.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select

from app.config import get_settings
from app.db import SessionFactory
from app.identity.models import LoginToken, MailSend
from app.identity.service import request_magic_link

ATTEMPTS = 6
ALLOWED = 2


@pytest.mark.parametrize("shared_source", [True, False], ids=["source_cap", "public_share"])
def test_parallel_public_signups_stop_at_the_cap(
    monkeypatch: pytest.MonkeyPatch, shared_source: bool
) -> None:
    settings = get_settings()
    reserve = 5
    if shared_source:
        source_cap, daily_cap = ALLOWED, 1_000_000
    else:
        with SessionFactory() as session:
            day_ago = datetime.now(UTC) - timedelta(days=1)
            recent = session.scalar(
                select(func.count()).select_from(MailSend).where(MailSend.created_at > day_ago)
            )
        source_cap, daily_cap = ATTEMPTS, int(recent or 0) + reserve + ALLOWED

    monkeypatch.setattr(settings, "public_signup_enabled", True)
    # A fresh key per run, so committed rows from an earlier run never share a source.
    monkeypatch.setattr(settings, "internal_api_key", uuid4().hex)
    monkeypatch.setattr(settings, "signup_allowlist", "friend@example.com")
    monkeypatch.setattr(settings, "mail_per_source_hourly", source_cap)
    monkeypatch.setattr(settings, "mail_daily_cap", daily_cap)
    monkeypatch.setattr(settings, "mail_daily_member_reserve", reserve)
    monkeypatch.setattr("app.identity.service.send_magic_link", lambda **_: True)
    addresses = [f"{uuid4().hex}@example.com" for _ in range(ATTEMPTS)]
    barrier = Barrier(ATTEMPTS)

    def attempt(n: int) -> bool:
        ip = "192.0.2.1" if shared_source else f"192.0.2.{n + 1}"
        with SessionFactory() as session:
            barrier.wait(timeout=10)
            return request_magic_link(session, email=addresses[n], client_ip=ip) is not None

    try:
        with ThreadPoolExecutor(max_workers=ATTEMPTS) as pool:
            assert sum(pool.map(attempt, range(ATTEMPTS))) == ALLOWED
        with SessionFactory() as session:
            for column in (LoginToken.email, MailSend.recipient):
                rows = session.scalar(select(func.count()).where(column.in_(addresses)))
                assert rows == ALLOWED
    finally:
        with SessionFactory.begin() as session:
            session.execute(delete(LoginToken).where(LoginToken.email.in_(addresses)))
            session.execute(delete(MailSend).where(MailSend.recipient.in_(addresses)))
