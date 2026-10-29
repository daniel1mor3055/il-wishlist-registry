"""Catalog search, as the add-item screen uses it."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.catalog.models import Chain
from tests.factories import make_catalog_item, make_couple, sign_in

SEARCH = "/api/v1/catalog/search"


@pytest.fixture
def owner(session: Session) -> dict[str, str]:
    return {"X-Session-Token": sign_in(session, make_couple(session))}


def test_search_needs_a_session(client: TestClient) -> None:
    assert client.get(SEARCH).status_code == 401


def test_a_word_from_the_retailers_own_title_finds_the_product(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    """The words a couple types often live in the long title, not the short one."""
    make_catalog_item(
        session,
        title="עגלת תינוק",
        source_title="עגלת תינוק דו-כיוונית אורגני אפור",
        price_agorot=129_000,
    )

    body = client.get(SEARCH, headers=owner, params={"q": "אורגני"}).json()

    assert any(result["title"] == "עגלת תינוק" for result in body["results"])


def test_results_are_ordered_by_similarity_then_price(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    """A list that reshuffles between keystrokes reads as broken."""
    make_catalog_item(
        session,
        title="sameword",
        source_title="sameword",
        vendor=None,
        price_agorot=90_000,
        category="toys",
    )
    make_catalog_item(
        session,
        title="sameword extra",
        source_title="sameword extra",
        vendor=None,
        price_agorot=3_000,
        category="toys",
    )

    first = client.get(SEARCH, headers=owner, params={"q": "sameword"}).json()["results"]
    again = client.get(SEARCH, headers=owner, params={"q": "sameword"}).json()["results"]

    assert [row["id"] for row in first] == [row["id"] for row in again]
    assert first[0]["title"] == "sameword"
    assert first[0]["priceAgorot"] == 90_000


def test_the_category_filter_narrows(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    make_catalog_item(session, title="פילטר בדיקה", category="bath", price_agorot=5_000)
    make_catalog_item(session, title="פילטר בדיקה", category="toys", price_agorot=5_000)

    body = client.get(SEARCH, headers=owner, params={"q": "פילטר בדיקה", "category": "bath"}).json()

    assert body["total"] == 1
    assert body["results"][0]["category"] == "bath"


def test_the_total_is_the_match_count_not_the_page_size(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    """So the screen can say "there are more" without lying about how many."""
    for index in range(4):
        make_catalog_item(session, title="ספירה בדיקה", price_agorot=1_000 + index)

    body = client.get(SEARCH, headers=owner, params={"q": "ספירה בדיקה", "limit": 2}).json()

    assert len(body["results"]) == 2
    assert body["total"] == 4


def test_an_empty_query_browses_rather_than_erroring(
    client: TestClient, owner: dict[str, str]
) -> None:
    body = client.get(SEARCH, headers=owner, params={"limit": 5}).json()

    assert len(body["results"]) <= 5
    assert body["total"] >= len(body["results"])


def test_a_query_that_matches_nothing_is_an_empty_list(
    client: TestClient, owner: dict[str, str]
) -> None:
    body = client.get(SEARCH, headers=owner, params={"q": "זזזזזזזז"}).json()

    assert body["results"] == []
    assert body["total"] == 0
    assert body["facets"] == {"chains": [], "categories": [], "vendors": []}


def _token() -> str:
    return f"tok{uuid.uuid4().hex}"


def _chain(session: Session) -> Chain:
    slug = f"c{uuid.uuid4().hex[:12]}"
    chain = Chain(slug=slug, name_he=slug, site_url=f"https://{slug}.example.test")
    session.add(chain)
    session.flush()
    return chain


def _item(session: Session, token: str, chain: Chain, **overrides: object):
    fields: dict[str, object] = {
        "chain": chain,
        "title": token,
        "source_title": token,
        "vendor": None,
    }
    fields.update(overrides)
    return make_catalog_item(session, **fields)


def test_chains_filter_together_and_facets_keep_the_other_stores(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    token = _token()
    first = _chain(session)
    second = _chain(session)
    _item(session, token, first, category="mobility")
    _item(session, token, first, category="mobility")
    _item(session, token, second, category="toys")
    _item(session, token, first, category="mobility", removed_at=datetime.now(UTC))

    both = client.get(
        SEARCH,
        headers=owner,
        params={"q": token, "chain": [first.slug, second.slug]},
    ).json()
    assert both["total"] == 3

    narrowed = client.get(
        SEARCH,
        headers=owner,
        params={"q": token, "chain": first.slug, "category": "toys"},
    ).json()
    assert narrowed["total"] == 0
    chain_counts = {row["slug"]: row for row in narrowed["facets"]["chains"]}
    assert chain_counts[first.slug]["count"] == 0
    assert chain_counts[first.slug]["nameHe"] == first.name_he
    assert chain_counts[second.slug]["count"] == 1
    # Category counts ignore the category filter and keep the chain filter.
    assert {row["value"]: row["count"] for row in narrowed["facets"]["categories"]} == {
        "mobility": 2
    }

    only_first = client.get(
        SEARCH, headers=owner, params={"q": token, "chain": first.slug}
    ).json()
    assert only_first["total"] == 2
    assert {row["value"]: row["count"] for row in only_first["facets"]["categories"]} == {
        "mobility": 2
    }


def test_vendor_match_is_case_insensitive_on_trimmed_text(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    token = _token()
    chain = _chain(session)
    _item(session, token, chain, vendor="Acme")
    _item(session, token, chain, vendor="  acme  ")
    _item(session, token, chain, vendor="Other")
    _item(session, token, chain, vendor="   ")
    _item(session, token, chain, vendor=None)

    body = client.get(SEARCH, headers=owner, params={"q": token, "vendor": "ACME"}).json()

    assert body["total"] == 2
    open_search = client.get(SEARCH, headers=owner, params={"q": token}).json()
    assert open_search["total"] == 5
    vendors = {row["value"].lower(): row["count"] for row in open_search["facets"]["vendors"]}
    assert vendors == {"acme": 2, "other": 1}


def test_price_bounds_are_inclusive(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    token = _token()
    chain = _chain(session)
    for price in (999, 1_000, 2_500, 2_501):
        _item(session, token, chain, price_agorot=price)

    body = client.get(
        SEARCH,
        headers=owner,
        params={"q": token, "price_min": 1_000, "price_max": 2_500},
    ).json()

    assert body["total"] == 2
    assert sorted(row["priceAgorot"] for row in body["results"]) == [1_000, 2_500]


def test_on_sale_keeps_a_higher_compare_at_price(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    token = _token()
    chain = _chain(session)
    sale = _item(session, token, chain, price_agorot=1_000, compare_at_agorot=1_500)
    _item(session, token, chain, price_agorot=1_000, compare_at_agorot=1_000)
    _item(session, token, chain, price_agorot=1_000, compare_at_agorot=None)
    _item(session, token, chain, price_agorot=2_000, compare_at_agorot=1_500)

    body = client.get(SEARCH, headers=owner, params={"q": token, "on_sale": "true"}).json()

    assert body["total"] == 1
    assert body["results"][0]["id"] == str(sale.id)


def test_price_sort_overrides_similarity_and_tie_breaks_on_id(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    token = _token()
    chain = _chain(session)
    closer = _item(session, token, chain, price_agorot=50_000)
    longer = {"title": f"{token} more", "source_title": f"{token} more", "price_agorot": 1_000}
    _item(session, token, chain, **longer)
    _item(session, token, chain, **longer)

    relevance = client.get(SEARCH, headers=owner, params={"q": token, "sort": "relevance"}).json()
    ascending = client.get(SEARCH, headers=owner, params={"q": token, "sort": "price_asc"}).json()
    descending = client.get(SEARCH, headers=owner, params={"q": token, "sort": "price_desc"}).json()
    again = client.get(SEARCH, headers=owner, params={"q": token, "sort": "price_asc"}).json()

    assert relevance["results"][0]["id"] == str(closer.id)
    assert [row["priceAgorot"] for row in ascending["results"]] == [1_000, 1_000, 50_000]
    assert [row["priceAgorot"] for row in descending["results"]] == [50_000, 1_000, 1_000]
    tied_up = [row["id"] for row in ascending["results"] if row["priceAgorot"] == 1_000]
    tied_down = [row["id"] for row in descending["results"] if row["priceAgorot"] == 1_000]
    assert tied_up == tied_down
    assert [row["id"] for row in again["results"]] == [row["id"] for row in ascending["results"]]


def test_offset_pages_are_stable(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    token = _token()
    chain = _chain(session)
    for price in (400, 100, 300, 200, 500):
        _item(session, token, chain, price_agorot=price)

    def page(offset: int) -> list[str]:
        body = client.get(
            SEARCH,
            headers=owner,
            params={"q": token, "sort": "price_asc", "limit": 2, "offset": offset},
        ).json()
        return [row["id"] for row in body["results"]]

    full = client.get(
        SEARCH,
        headers=owner,
        params={"q": token, "sort": "price_asc", "limit": 5},
    ).json()
    assert [row["priceAgorot"] for row in full["results"]] == [100, 200, 300, 400, 500]
    assert page(0) + page(2) + page(4) == [row["id"] for row in full["results"]]
    assert page(2) == page(2)


def test_vendor_facet_counts_sum_to_the_total_when_no_vendor_is_selected(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    token = _token()
    chain = _chain(session)
    _item(session, token, chain, vendor="North")
    _item(session, token, chain, vendor="North")
    _item(session, token, chain, vendor="South")
    _item(session, token, chain, vendor="East")

    body = client.get(SEARCH, headers=owner, params={"q": token}).json()

    assert body["total"] == 4
    assert sum(row["count"] for row in body["facets"]["vendors"]) == body["total"]

    picked = client.get(SEARCH, headers=owner, params={"q": token, "vendor": "north"}).json()
    assert picked["total"] == 2
    assert {row["value"]: row["count"] for row in picked["facets"]["vendors"]} == {
        "North": 2,
        "South": 1,
        "East": 1,
    }

    missing = client.get(SEARCH, headers=owner, params={"q": token, "vendor": "Missing"}).json()
    assert missing["total"] == 0
    assert {row["value"]: row["count"] for row in missing["facets"]["vendors"]}["Missing"] == 0


def test_vendor_facets_keep_the_top_counts_and_a_selected_outlier(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    token = _token()
    chain = _chain(session)
    for index in range(40):
        _item(session, token, chain, vendor=f"Top{index:02d}")
    _item(session, token, chain, vendor="ZZ-Outlier")

    body = client.get(SEARCH, headers=owner, params={"q": token}).json()
    values = [row["value"] for row in body["facets"]["vendors"]]
    assert len(values) == 40
    assert "ZZ-Outlier" not in values

    picked = client.get(
        SEARCH, headers=owner, params={"q": token, "vendor": "zz-outlier"}
    ).json()
    picked_values = [row["value"] for row in picked["facets"]["vendors"]]
    assert "ZZ-Outlier" in picked_values
    assert len(picked_values) == 41


def test_overlong_filter_lists_are_rejected(
    client: TestClient, owner: dict[str, str]
) -> None:
    chains = client.get(
        SEARCH, headers=owner, params={"chain": [f"c{index}" for index in range(11)]}
    )
    assert chains.status_code == 422
    assert (
        client.get(
            SEARCH, headers=owner, params={"vendor": [f"v{i}" for i in range(21)]}
        ).status_code
        == 422
    )
    assert client.get(SEARCH, headers=owner, params={"vendor": "v" * 121}).status_code == 422
    assert client.get(SEARCH, headers=owner, params={"offset": -1}).status_code == 422
    assert client.get(SEARCH, headers=owner, params={"price_min": -1}).status_code == 422
    assert client.get(SEARCH, headers=owner, params={"sort": "newest"}).status_code == 422
