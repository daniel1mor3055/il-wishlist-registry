"""Browsing by need (D66): families, subcategories, price bands, Hebrew word forms.

Every test scopes its rows with a random token, because the catalog table also
holds whatever the dev database has synced.
"""

from __future__ import annotations

import re
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.catalog.derive import family_key
from app.catalog.models import Chain
from app.catalog.search_terms import named_subcategory, word_pattern
from tests.factories import make_catalog_item, make_couple, sign_in

SEARCH = "/api/v1/catalog/search"


@pytest.fixture
def owner(session: Session) -> dict[str, str]:
    return {"X-Session-Token": sign_in(session, make_couple(session))}


def _token() -> str:
    return f"tok{uuid.uuid4().hex}"


def _chain(session: Session) -> Chain:
    slug = f"c{uuid.uuid4().hex[:12]}"
    chain = Chain(slug=slug, name_he=slug, site_url=f"https://{slug}.example.test")
    session.add(chain)
    session.flush()
    return chain


def _item(session: Session, chain: Chain, title: str, **overrides: object):
    fields: dict[str, object] = {"chain": chain, "title": title, "source_title": None}
    fields.update(overrides)
    return make_catalog_item(session, **fields)


def _search(client: TestClient, owner: dict[str, str], **params: object) -> dict:
    response = client.get(SEARCH, headers=owner, params=params)
    assert response.status_code == 200
    return response.json()


def test_colour_variants_are_one_card_and_one_count(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    """D66: five colours of one stroller filled the first screen."""
    token = _token()
    chain = _chain(session)
    family = uuid.uuid4().hex[:16]
    for colour in ("שחור", "אפור", "בז"):
        _item(session, chain, f"{token} {colour}", family_key=family, price_agorot=10_000)
    _item(session, chain, f"{token} אחר", price_agorot=10_000)

    body = _search(client, owner, q=token)

    assert body["total"] == 2
    assert len(body["results"]) == 2
    assert body["facets"]["chains"][0]["count"] == 2
    grouped = next(row for row in body["results"] if row["family"])
    assert len(grouped["family"]) == 3
    assert grouped["id"] in {member["id"] for member in grouped["family"]}


def test_family_key_ignores_the_colourway_only() -> None:
    def key(title: str, price: int = 100) -> str:
        return family_key("shop", "brand", price, title)

    assert key("עגלת מיוס 3 שלד כרום ידית חומה") == key("עגלת מיוס 3 שלד שחור ידית שחורה")
    assert key("שמיכה פסים אפור") == key("שמיכה פסים ורוד")
    assert key("טיולון אורפאו קאמל | Orfeo camel") == key("טיולון אורפאו ירוק | Orfeo Moss Green")
    assert key("עגלה בוס") != key("עגלה פרו")
    assert key("שמיכה ורוד") != key("שמיכה ורוד", price=200)


def test_a_subcategory_has_its_own_price_thirds(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    """D66: "cheap" means cheap for this need, not for the whole catalog."""
    token = _token()
    chain = _chain(session)
    for shekels in (100, 200, 300, 400, 500, 600):
        _item(
            session,
            chain,
            f"{token} {shekels}",
            subcategory="strollers",
            price_agorot=shekels * 100,
        )

    body = _search(client, owner, q=token, subcategory="strollers")
    bands = {band["value"]: band for band in body["facets"]["priceBands"]}

    assert body["total"] == 6
    assert [bands[v]["count"] for v in ("low", "mid", "high")] == [2, 2, 2]
    assert bands["low"]["minAgorot"] is None
    assert bands["high"]["maxAgorot"] is None
    cheap = _search(client, owner, q=token, subcategory="strollers", band="low")
    middle = _search(client, owner, q=token, subcategory="strollers", band="mid")
    assert cheap["total"] == 2
    assert middle["total"] == 2
    assert {band["count"] for band in middle["facets"]["priceBands"]} == {2}


def test_subcategory_filter_and_facet(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    token = _token()
    chain = _chain(session)
    _item(session, chain, f"{token} א", subcategory="strollers")
    _item(session, chain, f"{token} ב", subcategory="strollers")
    _item(session, chain, f"{token} ג", subcategory="bottles")

    open_search = _search(client, owner, q=token)
    strollers = _search(client, owner, q=token, subcategory="strollers")

    assert {(f["value"], f["count"]) for f in open_search["facets"]["subcategories"]} == {
        ("strollers", 2),
        ("bottles", 1),
    }
    assert strollers["total"] == 2
    assert {f["value"] for f in strollers["facets"]["subcategories"]} == {"strollers", "bottles"}


def test_title_facets_inside_a_subcategory(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    token = _token()
    chain = _chain(session)
    _item(session, chain, f"מזרן לעריסה {token}", subcategory="mattresses")
    _item(session, chain, f"מזרן למיטה {token}", subcategory="mattresses")
    _item(session, chain, f"מזרן למיטה גדולה {token}", subcategory="mattresses")

    body = _search(client, owner, q=token, subcategory="mattresses")
    narrowed = _search(client, owner, q=token, subcategory="mattresses", facet="למיטה")

    assert {(f["value"], f["count"]) for f in body["facets"]["titleFacets"]} == {
        ("לעריסה", 1),
        ("למיטה", 2),
    }
    assert narrowed["total"] == 2


def test_a_query_that_names_a_need_offers_the_jump(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    _item(session, _chain(session), f"טיולון {_token()}", subcategory="light_strollers")

    body = _search(client, owner, q="טיולונים")

    assert body["subcategoryHint"]["value"] == "light_strollers"
    assert body["subcategoryHint"]["count"] >= 1
    assert named_subcategory(["עגלת", "תאומים"]) == "twin_strollers"
    assert named_subcategory(["עגלה"]) == "strollers"


def test_a_need_word_finds_products_whose_title_lacks_it(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    """Token-AND: each word may match the title, the brand, or the product's need."""
    token = _token()
    _item(session, _chain(session), f"{token} Air Plus", subcategory="light_strollers")
    _item(session, _chain(session), f"{token} Plus", subcategory="bottles")

    body = _search(client, owner, q=f"טיולון {token}")

    assert [row["title"] for row in body["results"]] == [f"{token} Air Plus"]


@pytest.mark.parametrize(
    ("typed", "title"),
    [
        ("עגלות", "עגלה"),
        ("עגלה", "עגלת"),
        ("לעגלה", "עגלה"),
        ("מוצצים", "מוצץ"),
        ("סייבקס", "Cybex"),
        ("cybex", "סייבקס"),
    ],
)
def test_hebrew_word_forms_and_brand_scripts_match(
    client: TestClient, owner: dict[str, str], session: Session, typed: str, title: str
) -> None:
    token = _token()
    _item(session, _chain(session), f"{title} {token}")

    body = _search(client, owner, q=f"{typed} {token}")

    assert body["total"] == 1


@pytest.mark.parametrize(
    "typed",
    ["babybreeze", "baby breeze", "babybrezza", "brezza", "בריזה", "בייבי בריזה", "בייביברזה"],
)
def test_brand_misspellings_and_joined_words_find_baby_brezza(
    client: TestClient, owner: dict[str, str], session: Session, typed: str
) -> None:
    """Pilot feedback: "babybreeze" found nothing, and Shilav titles omit the brand."""
    token = _token()
    _item(
        session,
        _chain(session),
        f"סטריליזטור חשמלי ומייבש {token}",
        vendor="בייבי ברזה Baby Brezza",
    )

    body = _search(client, owner, q=f"{typed} {token}")

    assert body["total"] == 1


def test_maakar_finds_a_sterilizer(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    """Shoppers type מעקר; shop titles say סטריליזטור."""
    token = _token()
    _item(
        session,
        _chain(session),
        f"סטריליזטור חשמלי ומייבש {token}",
        subcategory="sterilizers",
    )

    body = _search(client, owner, q=f"מעקר {token}")

    assert any(row["subcategory"] == "sterilizers" for row in body["results"])


def test_a_short_word_keeps_its_first_letter() -> None:
    """`כרית` must not lose its כ and match `ריהוט`."""
    assert not re.search(word_pattern("כרית"), "ריהוט לחדר")
    assert re.search(word_pattern("כרית"), "וכרית הנקה")


def test_stored_rank_orders_within_the_head_tier(
    client: TestClient, owner: dict[str, str], session: Session
) -> None:
    token = _token()
    _item(session, _chain(session), f"{token} low", rank_score=-1.0)
    _item(session, _chain(session), f"{token} high", rank_score=2.0)
    _item(session, _chain(session), f"{token} mid", rank_score=0.5)

    body = _search(client, owner, q=token)

    assert [row["title"] for row in body["results"]] == [
        f"{token} high",
        f"{token} mid",
        f"{token} low",
    ]
