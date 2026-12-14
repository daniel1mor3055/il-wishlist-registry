"""Hourly caps on guest writes, so clearing cookies cannot empty a couple's list.

Per guest, the ledger rows themselves are counted. Per client IP, `guest_writes`
is, because the ledger never stores an address. The IP comes from the web as
`X-Client-IP`, trusted only because the API is private and key-gated (D67, D70);
without it the IP cap is skipped.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.gifting.models import Blessing, Contribution, GuestWrite, Reservation

Kind = Literal["hold", "contribution", "blessing"]

WINDOW = timedelta(hours=1)

_LEDGER = {"hold": Reservation, "contribution": Contribution, "blessing": Blessing}


def hash_client_ip(raw: str | None) -> str | None:
    """HMAC of the address, or None when absent or unparsable. IPv6 counts per /64."""
    if not raw:
        return None
    try:
        address = ipaddress.ip_address(raw.strip())
    except ValueError:
        return None
    if isinstance(address, ipaddress.IPv6Address):
        address = address.ipv4_mapped or address
    if isinstance(address, ipaddress.IPv6Address):
        subject = str(ipaddress.IPv6Network(f"{address}/64", strict=False))
    else:
        subject = str(address)
    key = get_settings().internal_api_key.encode()
    return hmac.new(key, subject.encode(), hashlib.sha256).hexdigest()


def _caps(kind: Kind) -> tuple[int, int]:
    settings = get_settings()
    return {
        "hold": (settings.guest_hourly_holds, settings.ip_hourly_holds),
        "contribution": (settings.guest_hourly_contributions, settings.ip_hourly_contributions),
        "blessing": (settings.guest_hourly_blessings, settings.ip_hourly_blessings),
    }[kind]


def within_limits(
    session: Session,
    *,
    kind: Kind,
    registry_id: UUID,
    guest_id: UUID,
    ip_hash: str | None,
    units: int = 1,
) -> bool:
    """No locking: concurrent writes may overshoot a cap by a few, like `may_send`."""
    guest_cap, ip_cap = _caps(kind)
    since = datetime.now(UTC) - WINDOW

    if guest_cap > 0:
        row = _LEDGER[kind]
        used = session.scalar(
            select(func.count())
            .select_from(row)
            .where(row.registry_id == registry_id, row.guest_id == guest_id, row.created_at > since)
        )
        if int(used or 0) + units > guest_cap:
            return False

    if ip_hash is not None and ip_cap > 0:
        used = session.scalar(
            select(func.coalesce(func.sum(GuestWrite.units), 0)).where(
                GuestWrite.registry_id == registry_id,
                GuestWrite.ip_hash == ip_hash,
                GuestWrite.kind == kind,
                GuestWrite.created_at > since,
            )
        )
        if int(used or 0) + units > ip_cap:
            return False

    return True


def record_write(
    session: Session, *, kind: Kind, registry_id: UUID, ip_hash: str | None, units: int = 1
) -> None:
    """Adds to the caller's transaction, so a write that rolls back is not counted."""
    if ip_hash is None:
        return
    # SKIP LOCKED: pruning must never make a guest write wait on another one.
    stale = (
        select(GuestWrite.id)
        .where(
            GuestWrite.registry_id == registry_id,
            GuestWrite.created_at <= datetime.now(UTC) - WINDOW,
        )
        .with_for_update(skip_locked=True)
    )
    session.execute(
        delete(GuestWrite)
        .where(GuestWrite.id.in_(stale.scalar_subquery()))
        .execution_options(synchronize_session=False)
    )
    session.add(GuestWrite(registry_id=registry_id, kind=kind, ip_hash=ip_hash, units=units))
