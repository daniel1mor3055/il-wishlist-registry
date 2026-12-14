"""The add screen's needs home (D66): departments, ✓ from the couple's own items."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.catalog.models import Chain
from app.catalog.taxonomy import BY_KEY, DEPARTMENTS
from tests.factories import add_product, make_catalog_item, make_couple, make_registry, sign_in

NEEDS = "/api/v1/me/registry/needs"


def _chain(session: Session) -> Chain:
    slug = f"c{uuid.uuid4().hex[:12]}"
    chain = Chain(slug=slug, name_he=slug, site_url=f"https://{slug}.example.test")
    session.add(chain)
    session.flush()
    return chain


def _needs(body: dict) -> dict[str, dict]:
    return {need["key"]: need for dept in body["departments"] for need in dept["needs"]}


def test_needs_need_a_session_and_a_list(client: TestClient, session: Session) -> None:
    assert client.get(NEEDS).status_code == 401
    headers = {"X-Session-Token": sign_in(session, make_couple(session))}
    response = client.get(NEEDS, headers=headers)
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "no_registry"


def test_departments_in_order_with_older_needs_flagged_last(
    client: TestClient, session: Session
) -> None:
    couple = make_couple(session)
    registry = make_registry(session, couple=couple)
    registry.due_date = date(2027, 3, 1)
    session.flush()
    headers = {"X-Session-Token": sign_in(session, couple)}

    body = client.get(NEEDS, headers=headers).json()

    assert [dept["key"] for dept in body["departments"]] == list(DEPARTMENTS)
    assert body["dueDate"] == "2027-03-01"
    keys = _needs(body)
    assert "strollers" in keys
    for dept in body["departments"]:
        flags = [need["older"] for need in dept["needs"]]
        assert flags == sorted(flags), dept["key"]
        assert all(need["older"] == BY_KEY[need["key"]].older for need in dept["needs"])
    stroller = next(n for d in body["departments"] for n in d["needs"] if n["key"] == "strollers")
    assert stroller["terms"] == list(BY_KEY["strollers"].terms)
    assert body["essentials"]["total"] == sum(1 for sub in BY_KEY.values() if sub.essential)


def test_an_active_item_ticks_its_need_and_a_hidden_one_does_not(
    client: TestClient, session: Session
) -> None:
    """D45: a deactivated item is not on the list, so it does not tick the need."""
    couple = make_couple(session)
    registry = make_registry(session, couple=couple)
    chain = _chain(session)
    stroller = make_catalog_item(session, chain=chain, subcategory="strollers")
    monitor = make_catalog_item(session, chain=chain, subcategory="monitors")
    add_product(session, registry, chain_slug=chain.slug, external_id=stroller.external_id)
    add_product(
        session,
        registry,
        position=1,
        chain_slug=chain.slug,
        external_id=monitor.external_id,
        is_active=False,
    )
    headers = {"X-Session-Token": sign_in(session, couple)}

    body = client.get(NEEDS, headers=headers).json()
    needs = _needs(body)

    assert needs["strollers"]["onList"] is True
    assert needs["monitors"]["onList"] is False
    assert needs["strollers"]["total"] >= 1
    assert body["essentials"]["done"] == 1


def test_store_chips_narrow_every_need_to_those_stores(
    client: TestClient, session: Session
) -> None:
    """D66: the needs home's store chips recount totals and thumbnails for the picked stores."""
    couple = make_couple(session)
    make_registry(session, couple=couple)
    ours, theirs = _chain(session), _chain(session)
    for chain in (ours, theirs):
        make_catalog_item(
            session,
            chain=chain,
            subcategory="night_lights",
            image_url=f"https://x.test/{chain.slug}.jpg",
        )
    headers = {"X-Session-Token": sign_in(session, couple)}

    body = client.get(NEEDS, headers=headers, params={"chain": [ours.slug, "no-such-store"]}).json()
    lights = _needs(body)["night_lights"]

    assert body["selected"] == [ours.slug]
    assert {ours.slug, theirs.slug} <= {chain["slug"] for chain in body["chains"]}
    assert lights["total"] == 1
    assert lights["thumbnails"] == [f"https://x.test/{ours.slug}.jpg"]
    assert _needs(body)["strollers"]["total"] == 0


def test_a_product_without_a_photo_counts_but_is_never_a_thumbnail(
    client: TestClient, session: Session
) -> None:
    couple = make_couple(session)
    make_registry(session, couple=couple)
    chain = _chain(session)
    make_catalog_item(
        session, chain=chain, subcategory="night_lights", image_url=None, rank_score=9.0
    )
    make_catalog_item(
        session,
        chain=chain,
        subcategory="night_lights",
        title="מנורת לילה ירח",
        image_url="https://x.test/moon.jpg",
    )
    headers = {"X-Session-Token": sign_in(session, couple)}

    body = client.get(NEEDS, headers=headers, params={"chain": chain.slug}).json()
    lights = _needs(body)["night_lights"]

    assert lights["total"] == 2
    assert lights["thumbnails"] == ["https://x.test/moon.jpg"]
