"""Two guests each ask for 2 of the 3 units left (D63).

Same harness as `test_reserve_race.py`: separate connections, real commits.
A read-then-write would let both land.
"""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import func, select

from app.db import SessionFactory
from app.gifting.models import OCCUPYING_STATES, Reservation
from app.gifting.service import GiftingError, reserve_item
from app.registry.models import Registry, RegistryItem
from tests.factories import add_product


def attempt(
    slug: str, item_id: uuid.UUID, barrier: Barrier, quantity: int, key: str | None = None
) -> str:
    session = SessionFactory()
    try:
        barrier.wait(timeout=10)
        _, created = reserve_item(
            session,
            slug=slug,
            item_id=item_id,
            guest_id=uuid.uuid4(),
            idempotency_key=key or uuid.uuid4().hex,
            quantity=quantity,
        )
        return "won" if created else "replayed"
    except GiftingError as exc:
        return exc.code
    finally:
        session.close()


def race(slug: str, item_id: uuid.UUID, guests: int, quantity: int) -> list[str]:
    barrier = Barrier(guests)
    with ThreadPoolExecutor(max_workers=guests) as pool:
        futures = [
            pool.submit(attempt, slug, item_id, barrier, quantity) for _ in range(guests)
        ]
        return sorted(future.result() for future in futures)


def committed_item(registry: Registry, **overrides: object) -> RegistryItem:
    session = SessionFactory()
    item = add_product(session, registry, **overrides)
    session.commit()
    session.close()
    return item


def ledger(item_id: uuid.UUID) -> tuple[int, int]:
    session = SessionFactory()
    item = session.get(RegistryItem, item_id, populate_existing=True)
    occupying = session.execute(
        select(func.count()).where(
            Reservation.item_id == item_id, Reservation.state.in_(OCCUPYING_STATES)
        )
    ).scalar_one()
    result = (item.quantity_claimed, occupying)
    session.close()
    return result


def test_two_guests_cannot_both_take_two_of_three(committed_registry: Registry):
    """D63. Exactly one of the two taps wins, and the counter matches the ledger."""
    item = committed_item(committed_registry, quantity_wanted=3, title="bodysuits")

    results = race(committed_registry.slug, item.id, guests=2, quantity=2)

    assert results == ["item_already_reserved", "won"]
    claimed, occupying = ledger(item.id)
    assert claimed == occupying == 2
