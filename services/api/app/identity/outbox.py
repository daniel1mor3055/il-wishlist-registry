"""Soft caps on outgoing mail, so a stranger cannot spend the provider's daily quota (D69)."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from app.config import get_settings
from app.identity.models import MailSend

#: pg_advisory_xact_lock key for the shared mail budget ("MAIL").
MAIL_BUDGET_LOCK = 0x4D41494C


def source_hash(raw: str | None) -> str | None:
    """HMAC of the client IP (IPv6 per /64), or None when absent, unparsable or unkeyed.

    Domain-separated from the guest-write hash in `gifting/limits.py`, so the two
    tables never share an identifier. Without the key the API is not gated (D70)
    and `X-Client-IP` is anyone's to forge, so there is no source at all.
    """
    key = get_settings().internal_api_key
    if not key or not raw:
        return None
    try:
        address = ipaddress.ip_address(raw.strip())
    except ValueError:
        return None
    if isinstance(address, ipaddress.IPv6Address):
        address = address.ipv4_mapped or address
    subject = address.packed[:8] if address.version == 6 else address.packed
    return hmac.new(key.encode(), b"mail-source:v1:" + subject, hashlib.sha256).hexdigest()


def may_send(
    session: DbSession,
    *,
    recipient: str,
    public_source: str | None = None,
    public_signup: bool = False,
) -> bool:
    """Off public mode, no locking: two concurrent requests may overshoot a cap by one.

    In public mode every send takes the budget lock for the rest of the caller's
    transaction, so the caller must commit before it delivers the mail.
    """
    settings = get_settings()
    daily_cap = settings.mail_daily_cap
    if public_signup:
        # Public sign-up never runs uncapped: a 0 here refuses rather than disables.
        daily_cap -= settings.mail_daily_member_reserve
        if public_source is None or settings.mail_per_source_hourly <= 0 or daily_cap <= 0:
            return False
    if settings.public_signup_enabled:
        session.execute(select(func.pg_advisory_xact_lock(MAIL_BUDGET_LOCK)))

    now = datetime.now(UTC)
    hour_ago = now - timedelta(hours=1)
    day_ago = now - timedelta(days=1)
    to_recipient = MailSend.recipient == recipient.strip().lower()

    checks = [
        (settings.mail_per_recipient_hourly, (to_recipient, MailSend.created_at > hour_ago)),
        (settings.mail_per_recipient_daily, (to_recipient, MailSend.created_at > day_ago)),
        (daily_cap, (MailSend.created_at > day_ago,)),
    ]
    if public_signup:
        from_source = (MailSend.source_hash == public_source, MailSend.created_at > hour_ago)
        checks.append((settings.mail_per_source_hourly, from_source))
    for cap, where in checks:
        if cap <= 0:
            continue
        count = session.scalar(select(func.count()).select_from(MailSend).where(*where))
        if int(count or 0) >= cap:
            return False
    return True


def record_send(
    session: DbSession, *, kind: str, recipient: str, public_source: str | None = None
) -> None:
    session.add(
        MailSend(kind=kind, recipient=recipient.strip().lower(), source_hash=public_source)
    )
