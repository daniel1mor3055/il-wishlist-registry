"""Hourly caps on guest writes (rate limit ticket).

Anyone with the link can clear cookies, so without these one person could hold
every unit on a list, or post contributions the couple can never remove (D54).
Holds, contributions and blessings are capped per guest cookie and per client IP
for each registry; reports and releases are not, since they only move a guest's
own hold. Limits are shrunk here so each test makes a handful of requests.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.gifting.models import GuestWrite, Reservation
from app.registry.models import Registry, RegistryItem
from tests.factories import add_envelope, add_product, make_registry
from tests.test_money import bless, contribute
from tests.test_reserve import guest, refetch

RATE_LIMITED = {"detail": {"code": "rate_limited"}}


@pytest.fixture(autouse=True)
def small_caps(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "guest_hourly_holds", 3)
    monkeypatch.setattr(settings, "guest_hourly_contributions", 2)
    monkeypatch.setattr(settings, "guest_hourly_blessings", 2)
    monkeypatch.setattr(settings, "ip_hourly_holds", 5)
    monkeypatch.setattr(settings, "ip_hourly_contributions", 3)
    monkeypatch.setattr(settings, "ip_hourly_blessings", 3)


@pytest.fixture
def registry(session: Session) -> Registry:
    return make_registry(session)


@pytest.fixture
def item(session: Session, registry: Registry) -> RegistryItem:
    return add_product(session, registry, quantity_wanted=20)


@pytest.fixture
def envelope(session: Session, registry: Registry) -> RegistryItem:
    return add_envelope(session, registry)


def hold(
    client: TestClient,
    registry: Registry,
    item: RegistryItem,
    who: str,
    *,
    ip: str | None = None,
    quantity: int = 1,
    key: str | None = None,
):
    headers = {"X-Guest-Id": who, "Idempotency-Key": key or uuid.uuid4().hex}
    if ip is not None:
        headers["X-Client-IP"] = ip
    return client.post(
        f"/api/v1/public/registries/{registry.slug}/items/{item.id}/reservations",
        headers=headers,
        json={"quantity": quantity},
    )


def give(client: TestClient, registry: Registry, item: RegistryItem, who: str, ip: str):
    return client.post(
        f"/api/v1/public/registries/{registry.slug}/items/{item.id}/contributions",
        headers={"X-Guest-Id": who, "Idempotency-Key": uuid.uuid4().hex, "X-Client-IP": ip},
        json={"amountAgorot": 5_000},
    )


def wish(client: TestClient, registry: Registry, who: str, ip: str):
    return client.post(
        f"/api/v1/public/registries/{registry.slug}/blessings",
        headers={"X-Guest-Id": who, "Idempotency-Key": uuid.uuid4().hex, "X-Client-IP": ip},
        json={"giverName": "Ada", "message": "Mazal tov"},
    )


def test_holds_over_the_guest_cap_are_refused_and_claim_nothing(
    client: TestClient, session: Session, registry: Registry, item: RegistryItem
):
    who = guest()
    for _ in range(3):
        assert hold(client, registry, item, who).status_code == 201

    refused = hold(client, registry, item, who)

    assert refused.status_code == 429
    assert refused.json() == RATE_LIMITED
    assert refetch(session, item).quantity_claimed == 3
    assert hold(client, registry, item, guest()).status_code == 201


def test_the_guest_hold_cap_counts_units_not_taps(
    client: TestClient, session: Session, registry: Registry, item: RegistryItem
):
    who = guest()
    assert hold(client, registry, item, who, quantity=2).status_code == 201

    refused = hold(client, registry, item, who, quantity=2)

    assert refused.status_code == 429
    assert refetch(session, item).quantity_claimed == 2
    assert hold(client, registry, item, who, quantity=1).status_code == 201


def test_released_holds_still_count_toward_the_hour(
    client: TestClient, registry: Registry, item: RegistryItem
):
    who = guest()
    for _ in range(3):
        reservation_id = hold(client, registry, item, who).json()["reservationId"]
        released = client.delete(
            f"/api/v1/public/registries/{registry.slug}/reservations/{reservation_id}",
            headers={"X-Guest-Id": who},
        )
        assert released.status_code == 204

    assert hold(client, registry, item, who).json() == RATE_LIMITED


def test_fresh_cookies_from_one_ip_hit_the_ip_hold_cap(
    client: TestClient, registry: Registry, item: RegistryItem
):
    assert hold(client, registry, item, guest(), ip="203.0.113.7", quantity=3).status_code == 201
    assert hold(client, registry, item, guest(), ip="203.0.113.7", quantity=2).status_code == 201

    refused = hold(client, registry, item, guest(), ip="203.0.113.7")

    assert refused.status_code == 429
    assert refused.json() == RATE_LIMITED
    assert hold(client, registry, item, guest(), ip="198.51.100.4").status_code == 201


def test_ip_caps_are_per_registry(
    client: TestClient, session: Session, registry: Registry, item: RegistryItem
):
    other = make_registry(session)
    other_item = add_product(session, other, quantity_wanted=20)
    for _ in range(5):
        assert hold(client, registry, item, guest(), ip="203.0.113.7").status_code == 201

    assert hold(client, registry, item, guest(), ip="203.0.113.7").status_code == 429
    assert hold(client, other, other_item, guest(), ip="203.0.113.7").status_code == 201


def test_missing_client_ip_skips_the_ip_cap(
    client: TestClient, registry: Registry, item: RegistryItem
):
    for _ in range(8):
        assert hold(client, registry, item, guest()).status_code == 201


def test_an_unparsable_client_ip_skips_the_ip_cap(
    client: TestClient, registry: Registry, item: RegistryItem
):
    for _ in range(8):
        assert hold(client, registry, item, guest(), ip="not-an-ip").status_code == 201


def test_ipv6_addresses_in_one_slash_64_share_a_cap(
    client: TestClient, registry: Registry, item: RegistryItem
):
    for suffix in range(5):
        response = hold(client, registry, item, guest(), ip=f"2001:db8:1:2::{suffix + 1}")
        assert response.status_code == 201

    assert hold(client, registry, item, guest(), ip="2001:db8:1:2::ff").status_code == 429
    assert hold(client, registry, item, guest(), ip="2001:db8:1:3::1").status_code == 201


def test_a_replay_at_the_cap_is_not_refused(
    client: TestClient, registry: Registry, item: RegistryItem
):
    who = guest()
    key = uuid.uuid4().hex
    assert hold(client, registry, item, who, key=key).status_code == 201
    for _ in range(2):
        assert hold(client, registry, item, who).status_code == 201

    replay = hold(client, registry, item, who, key=key)

    assert replay.status_code == 200


def test_reports_and_releases_are_not_capped(
    client: TestClient, session: Session, registry: Registry, item: RegistryItem
):
    who = guest()
    ids = [
        hold(client, registry, item, who, ip="203.0.113.7").json()["reservationId"]
        for _ in range(3)
    ]
    assert hold(client, registry, item, who, ip="203.0.113.7").status_code == 429

    bought = client.post(
        f"/api/v1/public/registries/{registry.slug}/reservations/{ids[0]}/report",
        headers={"X-Guest-Id": who, "X-Client-IP": "203.0.113.7"},
        json={"purchased": True},
    )
    declined = client.post(
        f"/api/v1/public/registries/{registry.slug}/reservations/{ids[1]}/report",
        headers={"X-Guest-Id": who, "X-Client-IP": "203.0.113.7"},
        json={"purchased": False},
    )
    released = client.delete(
        f"/api/v1/public/registries/{registry.slug}/reservations/{ids[2]}",
        headers={"X-Guest-Id": who, "X-Client-IP": "203.0.113.7"},
    )

    assert (bought.status_code, declined.status_code, released.status_code) == (200, 200, 204)
    assert refetch(session, item).quantity_claimed == 1


def test_writes_older_than_an_hour_do_not_count(
    client: TestClient, session: Session, registry: Registry, item: RegistryItem
):
    who = guest()
    for _ in range(3):
        assert hold(client, registry, item, who, ip="203.0.113.7").status_code == 201
    assert hold(client, registry, item, who, ip="203.0.113.7").status_code == 429

    earlier = datetime.now(UTC) - timedelta(hours=2)
    session.execute(
        update(Reservation).where(Reservation.registry_id == registry.id).values(created_at=earlier)
    )
    session.execute(
        update(GuestWrite).where(GuestWrite.registry_id == registry.id).values(created_at=earlier)
    )

    assert hold(client, registry, item, who, ip="203.0.113.7").status_code == 201
    session.expire_all()
    rows = session.scalars(select(GuestWrite).where(GuestWrite.registry_id == registry.id)).all()
    assert [row.units for row in rows] == [1]


def test_contributions_over_the_guest_cap_are_refused(
    client: TestClient, session: Session, registry: Registry, envelope: RegistryItem
):
    who = guest()
    before = refetch(session, envelope).contributed_agorot
    for _ in range(2):
        assert contribute(client, registry, envelope, who, 5_000).status_code == 201

    refused = contribute(client, registry, envelope, who, 5_000)

    assert refused.status_code == 429
    assert refused.json() == RATE_LIMITED
    assert refetch(session, envelope).contributed_agorot == before + 10_000


def test_contributions_from_one_ip_hit_the_ip_cap(
    client: TestClient, registry: Registry, envelope: RegistryItem
):
    for _ in range(3):
        assert give(client, registry, envelope, guest(), "203.0.113.7").status_code == 201

    refused = give(client, registry, envelope, guest(), "203.0.113.7")

    assert refused.status_code == 429
    assert refused.json() == RATE_LIMITED
    assert give(client, registry, envelope, guest(), "198.51.100.4").status_code == 201


def test_blessings_over_the_guest_cap_are_refused(client: TestClient, registry: Registry):
    who = guest()
    for _ in range(2):
        assert bless(client, registry, who, message="Mazal tov").status_code == 201

    refused = bless(client, registry, who, message="Mazal tov")

    assert refused.status_code == 429
    assert refused.json() == RATE_LIMITED


def test_blessings_from_one_ip_hit_the_ip_cap(client: TestClient, registry: Registry):
    for _ in range(3):
        assert wish(client, registry, guest(), "203.0.113.7").status_code == 201

    refused = wish(client, registry, guest(), "203.0.113.7")

    assert refused.status_code == 429
    assert refused.json() == RATE_LIMITED
    assert wish(client, registry, guest(), "198.51.100.4").status_code == 201


def test_the_client_ip_is_stored_only_as_a_keyed_hash(
    client: TestClient, session: Session, registry: Registry, item: RegistryItem
):
    assert hold(client, registry, item, guest(), ip="203.0.113.7").status_code == 201

    row = session.scalars(select(GuestWrite).where(GuestWrite.registry_id == registry.id)).one()
    assert row.kind == "hold"
    assert len(row.ip_hash) == 64
    assert "203.0.113.7" not in row.ip_hash
