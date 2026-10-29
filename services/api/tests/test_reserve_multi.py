"""Several units of one item, in one tap (D63).

The ledger stays one row per unit. The counter moves by N in one conditional
update, or not at all.
"""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.gifting.models import Reservation
from app.registry.models import Registry, RegistryItem
from tests.factories import add_product, make_registry
from tests.test_reserve import my_holds, refetch, release, report


def guest() -> str:
    return str(uuid.uuid4())


def reserve(
    client: TestClient,
    registry: Registry,
    item: RegistryItem,
    who: str,
    key: str | None = None,
    *,
    quantity: int = 1,
):
    return client.post(
        f"/api/v1/public/registries/{registry.slug}/items/{item.id}/reservations",
        headers={"X-Guest-Id": who, "Idempotency-Key": key or uuid.uuid4().hex},
        json={"quantity": quantity},
    )


def rows(session: Session, item: RegistryItem) -> list[Reservation]:
    return list(
        session.execute(select(Reservation).where(Reservation.item_id == item.id)).scalars().all()
    )


def test_a_guest_holds_several_units_in_one_step(client: TestClient, session: Session):
    """D63. quantity 6, hold 3: claimed 3, keys `{k}`, `{k}:1`, `{k}:2`."""
    registry = make_registry(session)
    item = add_product(session, registry, quantity_wanted=6, title="bodysuits")
    who, key = guest(), uuid.uuid4().hex

    response = reserve(client, registry, item, who, key, quantity=3)

    assert response.status_code == 201
    body = response.json()
    assert body["state"] == "held"
    assert (body["item"]["quantityClaimed"], body["item"]["claimState"]) == (3, "available")
    assert body["reservationId"] == body["reservationIds"][0]
    assert len(body["reservationIds"]) == 3

    stored = {row.idempotency_key: str(row.id) for row in rows(session, item)}
    assert set(stored) == {key, f"{key}:1", f"{key}:2"}
    assert body["reservationIds"][0] == stored[key]
    assert set(body["reservationIds"]) == set(stored.values())
    assert refetch(session, item).quantity_claimed == 3

    holds = my_holds(client, registry, who).json()["holds"]
    assert {hold["reservationId"] for hold in holds} == set(body["reservationIds"])
    assert {hold["itemId"] for hold in holds} == {str(item.id)}


def test_replaying_the_key_returns_the_same_batch(client: TestClient, session: Session):
    """D63 / D32. The same key does not claim again, including for another guest."""
    registry = make_registry(session)
    item = add_product(session, registry, quantity_wanted=6, title="bodysuits")
    who, key = guest(), uuid.uuid4().hex

    first = reserve(client, registry, item, who, key, quantity=3)
    replay = reserve(client, registry, item, who, key, quantity=3)

    assert (first.status_code, replay.status_code) == (201, 200)
    assert replay.json()["reservationIds"] == first.json()["reservationIds"]
    assert refetch(session, item).quantity_claimed == 3
    assert len(rows(session, item)) == 3

    other = reserve(client, registry, item, guest(), key, quantity=1)
    assert other.status_code == 409
    assert other.json()["detail"] == {"code": "idempotency_key_reused"}
    assert refetch(session, item).quantity_claimed == 3


def test_quantity_over_remaining_writes_nothing(client: TestClient, session: Session):
    """D63. No partial claim. The 409 carries how many units are still free."""
    registry = make_registry(session)
    item = add_product(session, registry, quantity_wanted=6, title="bodysuits")

    over = reserve(client, registry, item, guest(), quantity=7)
    assert over.status_code == 409
    assert over.json()["detail"] == {"code": "item_already_reserved", "remaining": 6}
    assert rows(session, item) == []
    assert refetch(session, item).quantity_claimed == 0

    assert reserve(client, registry, item, guest(), quantity=5).status_code == 201
    short = reserve(client, registry, item, guest(), quantity=2)
    assert short.status_code == 409
    assert short.json()["detail"] == {"code": "item_already_reserved", "remaining": 1}
    assert len(rows(session, item)) == 5
    assert refetch(session, item).quantity_claimed == 5


def test_report_and_release_move_each_unit(client: TestClient, session: Session):
    """D63 / D53. Report and release stay per row, and the counter follows."""
    registry = make_registry(session)
    item = add_product(session, registry, quantity_wanted=6, title="bodysuits")
    who = guest()
    ids = reserve(client, registry, item, who, quantity=3).json()["reservationIds"]
    first, second, third = ids

    assert release(client, registry, first, who).status_code == 204
    assert refetch(session, item).quantity_claimed == 2

    declined = report(client, registry, second, who, purchased=False)
    assert declined.json()["state"] == "released"
    assert refetch(session, item).quantity_claimed == 1

    bought = report(client, registry, third, who, purchased=True)
    assert bought.json()["state"] == "purchased"
    fresh = refetch(session, item)
    assert (fresh.quantity_claimed, fresh.claim_state) == (1, "available")

    undone = report(client, registry, third, who, purchased=False)
    assert undone.json()["state"] == "released"
    assert refetch(session, item).quantity_claimed == 0


def test_reporting_every_unit_marks_the_item_purchased(client: TestClient, session: Session):
    """D63. When every unit is reported bought, the item is purchased and the count stays."""
    registry = make_registry(session)
    item = add_product(session, registry, quantity_wanted=2, title="bodysuits")
    who = guest()
    ids = reserve(client, registry, item, who, quantity=2).json()["reservationIds"]

    for reservation_id in ids:
        response = report(client, registry, reservation_id, who, purchased=True)
        assert response.status_code == 200
        assert response.json()["state"] == "purchased"

    fresh = refetch(session, item)
    assert (fresh.quantity_claimed, fresh.claim_state) == (2, "purchased")
    occupying = session.execute(
        select(func.count()).where(
            Reservation.item_id == item.id, Reservation.state == "purchased"
        )
    ).scalar_one()
    assert occupying == fresh.quantity_claimed
