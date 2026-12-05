"""Soft caps on outgoing mail, so a stranger cannot spend the provider's daily quota (D69)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from app.config import get_settings
from app.identity.models import MailSend


def may_send(session: DbSession, *, recipient: str) -> bool:
    """No locking: two concurrent requests may overshoot a cap by one."""
    settings = get_settings()
    now = datetime.now(UTC)
    hour_ago = now - timedelta(hours=1)
    day_ago = now - timedelta(days=1)
    to_recipient = MailSend.recipient == recipient.strip().lower()

    checks = (
        (settings.mail_per_recipient_hourly, (to_recipient, MailSend.created_at > hour_ago)),
        (settings.mail_per_recipient_daily, (to_recipient, MailSend.created_at > day_ago)),
        (settings.mail_daily_cap, (MailSend.created_at > day_ago,)),
    )
    for cap, where in checks:
        if cap <= 0:
            continue
        count = session.scalar(select(func.count()).select_from(MailSend).where(*where))
        if int(count or 0) >= cap:
            return False
    return True


def record_send(session: DbSession, *, kind: str, recipient: str) -> None:
    session.add(MailSend(kind=kind, recipient=recipient.strip().lower()))
