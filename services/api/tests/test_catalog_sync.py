"""Full catalog sync against recorded store responses. No live network."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.catalog.models import CatalogItem, Chain
from app.catalog.product_text import clean_title
from app.catalog.service import search_catalog
from app.catalog.sync.chains import ChainSpec
from app.catalog.sync.http import (
    _ATTEMPTS,
    _MAX_RETRY_AFTER,
    FetchError,
    PoliteClient,
    RateLimitedError,
)
from app.catalog.sync.money import js_agorot, shekel_to_agorot
from app.catalog.sync.retitle import retitle
from app.catalog.sync.run import _MAX_RATE_LIMITED_IN_A_ROW, CHAIN_BUDGET_SECONDS, sync_chain
from app.catalog.sync.upsert import removal_refusal
from app.registry.catalog_prices import apply_catalog_prices
from app.registry.models import RegistryItem
from app.sync.models import CatalogSyncRun
from app.sync.runner import run_chains
from tests.factories import add_envelope, add_product, make_catalog_item, make_registry

ROOT = Path(__file__).resolve().parent / "fixtures" / "catalog_sync"
SPEC = ChainSpec("sync-fixture", "Fixture", "www.shilav.co.il")
_EXTRA_URLS = (
    b"<url><loc>https://www.shilav.co.il/products/extra-a</loc>"
    b"<lastmod>2026-01-01T00:00:00+00:00</lastmod></url>"
    b"<url><loc>https://www.shilav.co.il/products/extra-b</loc>"
    b"<lastmod>2026-01-01T00:00:00+00:00</lastmod></url>"
)
_PLAIN_URL = (
    "<url><loc>https://www.shilav.co.il/products/plain-widget</loc>"
    "<lastmod>2026-01-01T00:00:00+00:00</lastmod></url>"
)
_RUN_LOGGER = "app.catalog.sync.run"


def _sync_warnings(caplog: pytest.LogCaptureFixture) -> list[tuple[object, object]]:
    """D76: stop reasons log as allowlisted templates whose arguments are a slug and counts."""
    return [
        (record.msg, record.args)
        for record in caplog.records
        if record.name == _RUN_LOGGER and record.levelno >= logging.WARNING
    ]


def test_shekel_strings_become_agorot_without_floats() -> None:
    assert shekel_to_agorot("449.00") == 44_900
    assert shekel_to_agorot("10.5") == 1_050
    assert shekel_to_agorot("10") == 1_000
    assert shekel_to_agorot(10) == 1_000
    assert shekel_to_agorot(10.5) is None
    assert shekel_to_agorot("0.00") is None
    assert js_agorot(15_000) == 15_000
    assert js_agorot("15000") == 15_000
    assert js_agorot("449.00") is None


def test_catalog_items_do_not_store_stock() -> None:
    assert "available" not in CatalogItem.__table__.columns


def test_a_shops_stock_note_leaves_the_title() -> None:
    """D26: a delivery date in a title is stale stock data a guest would read."""
    assert clean_title("ארון קראפט 3 דלתות - זמין במלאי מתחילת ינואר") == "ארון קראפט 3 דלתות"
    assert clean_title("חדר עדן לבן (זמין לאספקה החל מסוף ינואר)") == "חדר עדן לבן"
    assert clean_title("רעשני חיות (צבע יסופק לפי זמינות במלאי)") == "רעשני חיות"
    assert clean_title("חיות מים (יחידה) דמות ישלח לפי זמינות במלאי לי גיא") == (
        "חיות מים (יחידה) לי גיא"
    )
    assert clean_title("סט מצעים מאזלין ארנב") == "סט מצעים מאזלין ארנב"


def test_retitle_applies_a_new_title_rule_to_stored_products(session: Session) -> None:
    """D26: the sync refetches only products whose sitemap moved, so stored titles re-derive."""
    stale = make_catalog_item(
        session,
        title="ארון קראפט 3 דלתות - זמין במלאי מתחילת ינואר",
        source_title=None,
    )

    retitle(session)

    assert stale.title == "ארון קראפט 3 דלתות"
    assert stale.source_title is None


def test_sync_creates_then_is_idempotent(session: Session) -> None:
    """Unmapped products are kept as other (D62). A second full run does not duplicate."""
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        return _disk(request)

    first = _run(session, handler, threshold=0)

    assert first.error is None
    assert first.created == 3
    assert first.fetched == 3
    rows = _rows(session)
    assert rows["1001"].category == "mobility"
    assert rows["1001"].price_agorot == 44_900
    assert rows["1001"].compare_at_agorot == 49_900
    assert rows["1001"].handle == "city-mini"
    assert "available" not in rows["1001"].variants[0]
    assert rows["1002"].category == "other"
    assert rows["1003"].price_agorot == 15_000
    assert rows["1003"].category == "feeding"

    calls.clear()
    second = _run(session, handler, threshold=0)

    assert second.created == 0
    assert second.updated == 0
    assert second.removed == 0
    assert second.fetched == 0
    assert second.changes == ()
    assert "/products.json" not in calls
    assert not any(path.endswith(".js") for path in calls)
    assert len(_rows(session)) == 3


def test_changed_lastmod_refetches_only_that_handle(session: Session) -> None:
    lastmods = {
        "alpha": "2026-01-01T00:00:00+00:00",
        "beta": "2026-01-01T00:00:00+00:00",
    }
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        calls.append(path)
        if path == "/sitemap.xml":
            return httpx.Response(200, content=_read("sitemap_index.xml"))
        if path == "/sitemap_products_1.xml":
            return httpx.Response(200, content=_sitemap(lastmods))
        if path == "/products/alpha.js":
            return httpx.Response(200, content=_js("alpha", 2001, 10_000))
        if path == "/products/beta.js":
            return httpx.Response(200, content=_js("beta", 2002, 11_000))
        return httpx.Response(404)

    first = _run(session, handler)
    assert first.created == 2
    assert "/products.json" not in calls

    calls.clear()
    lastmods["beta"] = "2026-06-01T00:00:00+00:00"
    second = _run(session, handler)

    assert second.fetched == 1
    assert second.updated == 1
    assert "/products/alpha.js" not in calls
    assert calls.count("/products/beta.js") == 1
    assert "/products.json" not in calls
    session.expire_all()
    rows = _rows(session)
    assert rows["2001"].price_agorot == 10_000
    assert rows["2002"].price_agorot == 11_000


def test_a_missing_sitemap_handle_is_removed_and_hidden_from_search(session: Session) -> None:
    """D62: gone from a successful sitemap, hidden from search, list copy kept."""
    _run(session, _disk, threshold=0)
    chain_id = _rows(session)["1001"].chain_id
    _live_row(session, chain_id, "9001", "extra-a")
    _live_row(session, chain_id, "9002", "extra-b")
    session.flush()
    registry = make_registry(session)
    kept = add_product(
        session,
        registry,
        chain_slug=SPEC.slug,
        external_id="1002",
        title="Plain Widget",
        price_agorot=2_000,
    )
    trimmed = _read("sitemap_products_1.xml").replace(_PLAIN_URL.encode(), b"")
    trimmed = trimmed.replace(b"</urlset>", _EXTRA_URLS + b"</urlset>")
    result = _run(session, lambda request: _disk(request, product_sitemap=trimmed), threshold=0)

    assert result.error is None
    assert result.removed == 1
    session.expire_all()
    rows = _rows(session)
    assert rows["1002"].removed_at is not None
    assert rows["1001"].removed_at is None
    assert search_catalog(session, query="Plain Widget").total == 0
    found = search_catalog(session, query="City Mini")
    assert any(row.title == "City Mini" for row in found.results)
    assert session.get(RegistryItem, kept.id) is not None
    assert kept.price_agorot == 2_000


def test_an_empty_product_sitemap_removes_nothing(session: Session) -> None:
    _run(session, _disk, threshold=0)
    empty = (
        b'<?xml version="1.0" encoding="UTF-8"?>'
        b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"></urlset>'
    )
    result = _run(session, lambda request: _disk(request, product_sitemap=empty), threshold=0)

    assert result.removed == 0
    assert result.error is not None
    assert "empty" in result.error
    session.expire_all()
    assert all(row.removed_at is None for row in _rows(session).values())


def test_a_large_drop_removes_nothing(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    _run(session, _disk, threshold=0)
    trimmed = _read("sitemap_products_1.xml").replace(_PLAIN_URL.encode(), b"")
    with caplog.at_level(logging.WARNING, logger=_RUN_LOGGER):
        result = _run(
            session, lambda request: _disk(request, product_sitemap=trimmed), threshold=0
        )

    assert result.removed == 0
    assert result.error == "refusing removals: would remove 1 of 3 live rows"
    assert _sync_warnings(caplog) == [
        ("catalog sync for %s refused removals: %s of %s live rows", (SPEC.slug, 1, 3))
    ]
    session.expire_all()
    assert all(row.removed_at is None for row in _rows(session).values())


def test_an_empty_seen_set_refuses_every_live_row(session: Session) -> None:
    chain, _gone = _seed_visible_outsider(session)

    refusal = removal_refusal(session, chain.id, set())

    assert refusal is not None
    assert refusal.empty_sitemap
    assert refusal.missing == refusal.live == len(_KEEPERS) + 1
    assert refusal.message == "refusing removals: empty product sitemap"


def test_a_sitemap_error_removes_nothing(session: Session) -> None:
    _run(session, _disk, threshold=0)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/sitemap.xml":
            return httpx.Response(500)
        return httpx.Response(404)

    result = _run(session, handler, threshold=0)

    assert result.removed == 0
    assert result.error
    session.expire_all()
    assert all(row.removed_at is None for row in _rows(session).values())


def test_persistent_json_limit_falls_back_to_js(session: Session) -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path == "/products.json":
            return httpx.Response(429, headers={"Retry-After": "0"})
        return _disk(request)

    result = _run(session, handler, threshold=0)

    assert result.error is None
    assert result.created == 1
    assert calls.count("/products.json") == 5
    rows = _rows(session)
    assert rows["1003"].price_agorot == 15_000
    assert "1001" not in rows


def test_persistent_rate_limit_gives_up_without_removing(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    _chain, gone = _seed_visible_outsider(session)
    new_handles = [f"new-{index}" for index in range(_MAX_RATE_LIMITED_IN_A_ROW + 1)]
    lastmods = _with_keepers(
        {handle: "2026-06-01T00:00:00+00:00" for handle in new_handles}
    )
    slept: list[float] = []
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        path = request.url.path
        if path == "/sitemap.xml":
            return httpx.Response(200, content=_read("sitemap_index.xml"))
        if path == "/sitemap_products_1.xml":
            return httpx.Response(200, content=_sitemap(lastmods))
        if path == "/products.json" or path.endswith(".js"):
            return httpx.Response(429, headers={"Retry-After": "3600"})
        return httpx.Response(404)

    with caplog.at_level(logging.WARNING, logger=_RUN_LOGGER):
        result = _run(
            session,
            handler,
            threshold=0,
            sleeper=slept.append,
            clock=lambda: 0.0,
        )

    assert result.fetched == 0
    assert result.removed == 0
    assert result.error == "rate limited: gave up after 0 products"
    assert _sync_warnings(caplog) == [
        ("catalog sync for %s stopped: rate limited after %s products", (SPEC.slug, 0))
    ]
    assert slept == [_MAX_RETRY_AFTER] * _ATTEMPTS * (1 + _MAX_RATE_LIMITED_IN_A_ROW)
    for handle in new_handles[:-1]:
        assert calls.count(f"/products/{handle}.js") == _ATTEMPTS
    assert f"/products/{new_handles[-1]}.js" not in calls
    assert calls.count("/products.json") == _ATTEMPTS
    session.expire_all()
    assert gone.removed_at is None


def test_products_fetched_before_json_429_are_kept(session: Session) -> None:
    _chain, gone = _seed_visible_outsider(session)
    new_handles = [f"new-{index}" for index in range(_MAX_RATE_LIMITED_IN_A_ROW + 1)]
    lastmods = _with_keepers(
        {
            "city-mini": "2026-01-01T00:00:00+00:00",
            "plain-widget": "2026-01-01T00:00:00+00:00",
            **{handle: "2026-06-01T00:00:00+00:00" for handle in new_handles},
        }
    )
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        path = request.url.path
        if path == "/sitemap.xml":
            return httpx.Response(200, content=_read("sitemap_index.xml"))
        if path == "/sitemap_products_1.xml":
            return httpx.Response(200, content=_sitemap(lastmods))
        if path == "/products.json":
            if request.url.params.get("page", "1") == "1":
                return httpx.Response(200, content=_read("products_page_1.json"))
            return httpx.Response(429, headers={"Retry-After": "0"})
        if path.endswith(".js"):
            return httpx.Response(429, headers={"Retry-After": "0"})
        return httpx.Response(404)

    result = _run(session, handler, threshold=0, clock=lambda: 0.0)

    assert result.fetched == 2
    assert result.created == 2
    assert result.removed == 0
    assert result.error == "rate limited: gave up after 2 products"
    assert f"/products/{new_handles[-1]}.js" not in calls
    session.expire_all()
    rows = _rows(session)
    assert rows["1001"].price_agorot == 44_900
    assert rows["1002"].price_agorot == 2_000
    assert rows["1001"].removed_at is None
    assert gone.removed_at is None


def test_chain_budget_gives_up_without_removing(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    chain, gone = _seed_visible_outsider(session)
    _live_row(session, chain.id, "1001", "city-mini")
    _live_row(session, chain.id, "1002", "plain-widget")
    _live_row(session, chain.id, "1003", "missing-from-json")
    session.flush()
    lastmods = _with_keepers(
        {
            "city-mini": "2026-06-01T00:00:00+00:00",
            "plain-widget": "2026-06-01T00:00:00+00:00",
            "missing-from-json": "2026-06-01T00:00:00+00:00",
        }
    )
    now = {"t": 0.0}
    calls: list[str] = []
    ids = {"city-mini": 1001, "plain-widget": 1002, "missing-from-json": 1003}

    def clock() -> float:
        return now["t"]

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        calls.append(path)
        if path == "/sitemap.xml":
            return httpx.Response(200, content=_read("sitemap_index.xml"))
        if path == "/sitemap_products_1.xml":
            return httpx.Response(200, content=_sitemap(lastmods))
        if path.endswith(".js"):
            now["t"] = float(CHAIN_BUDGET_SECONDS)
            handle = path.removeprefix("/products/").removesuffix(".js")
            external = ids.get(handle)
            if external is None:
                return httpx.Response(404)
            return httpx.Response(200, content=_js(handle, external, 12_000))
        return httpx.Response(404)

    with caplog.at_level(logging.WARNING, logger=_RUN_LOGGER):
        result = _run(session, handler, clock=clock)

    assert result.error == "chain time budget exceeded"
    assert _sync_warnings(caplog) == [
        ("catalog sync for %s stopped: time budget exceeded", (SPEC.slug,))
    ]
    assert result.removed == 0
    assert result.fetched == 1
    assert result.updated == 1
    assert "/products.json" not in calls
    assert calls.count("/products/city-mini.js") == 1
    assert "/products/plain-widget.js" not in calls
    session.expire_all()
    rows = _rows(session)
    assert rows["1001"].price_agorot == 12_000
    assert rows["1002"].price_agorot == 3_000
    assert gone.removed_at is None


def test_a_rate_limited_chain_does_not_stop_the_next(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.sync.runner.MODE", "test-limit")
    other = ChainSpec("sync-other", "Other", "motsesim.co.il")
    blocked = {
        f"new-{index}": "2026-01-01T00:00:00+00:00"
        for index in range(_MAX_RATE_LIMITED_IN_A_ROW + 1)
    }

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.url.host == other.host:
            if path == "/sitemap.xml":
                return httpx.Response(
                    200, content=_sitemap({"widget": "2026-01-01T00:00:00+00:00"})
                )
            if path == "/products/widget.js":
                return httpx.Response(200, content=_js("widget", 3001, 4_000))
            return httpx.Response(404)
        if path == "/sitemap.xml":
            return httpx.Response(200, content=_read("sitemap_index.xml"))
        if path == "/sitemap_products_1.xml":
            return httpx.Response(200, content=_sitemap(blocked))
        if path.endswith(".js"):
            return httpx.Response(429, headers={"Retry-After": "0"})
        return httpx.Response(404)

    client = PoliteClient(
        transport=httpx.MockTransport(handler),
        min_interval=0,
        sleeper=lambda _delay: None,
        clock=lambda: 0.0,
    )
    try:
        run_chains(session, client, (SPEC, other))
    finally:
        client.close()

    rows = session.scalars(
        select(CatalogSyncRun).where(CatalogSyncRun.mode == "test-limit")
    ).all()
    by_slug = {row.chain_slug: row for row in rows}
    assert by_slug[SPEC.slug].error == "rate limited: gave up after 0 products"
    assert by_slug[SPEC.slug].removed == 0
    assert by_slug[other.slug].error is None
    assert by_slug[other.slug].created == 1
    stored = session.scalar(
        select(CatalogItem)
        .join(Chain, Chain.id == CatalogItem.chain_id)
        .where(Chain.slug == other.slug, CatalogItem.external_id == "3001")
    )
    assert stored is not None


def test_retry_after_over_the_cap_is_clamped() -> None:
    slept: list[float] = []

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "3600"})

    with (
        PoliteClient(
            transport=httpx.MockTransport(handler),
            min_interval=0,
            sleeper=slept.append,
            clock=lambda: 0.0,
        ) as client,
        pytest.raises(RateLimitedError) as caught,
    ):
        client.get("https://www.shilav.co.il/products.json")
    assert isinstance(caught.value, FetchError)
    assert slept == [_MAX_RETRY_AFTER] * _ATTEMPTS


def test_a_final_server_error_is_returned() -> None:
    calls = {"n": 0}

    def handler(_request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(503)

    with PoliteClient(
        transport=httpx.MockTransport(handler),
        min_interval=0,
        sleeper=lambda _delay: None,
        clock=lambda: 0.0,
    ) as client:
        response = client.get("https://www.shilav.co.il/sitemap.xml")
    assert response.status_code == 503
    assert calls["n"] == _ATTEMPTS


def test_a_product_without_a_photo_is_kept_not_dropped(session: Session) -> None:
    """Baby Star mattresses with no photo never reached search; the card shows a glyph instead."""

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/sitemap.xml":
            return httpx.Response(200, content=_read("sitemap_index.xml"))
        if path == "/sitemap_products_1.xml":
            return httpx.Response(200, content=_sitemap({"no-photo": "2026-01-01T00:00:00+00:00"}))
        if path == "/products/no-photo.js":
            raw = json.loads(_js("no-photo", 2001, 16_900))
            raw.pop("featured_image")
            raw["title"] = "Breathing Crib Mattress"
            return httpx.Response(200, content=json.dumps(raw).encode())
        return httpx.Response(404)

    result = _run(session, handler)

    assert result.created == 1
    row = _rows(session)["2001"]
    assert row.image_url is None
    assert row.removed_at is None
    found = search_catalog(session, query="Breathing Crib Mattress", chains=[SPEC.slug])
    assert [(hit.external_id, hit.image_url) for hit in found.results] == [("2001", None)]


def test_price_updates_skip_group_gifts(session: Session) -> None:
    """D62: group gifts stay put. A ?variant= url gets that variant's price."""
    lastmod = {"value": "2026-01-01T00:00:00+00:00"}
    prices = [(503, 15_000), (504, 20_000)]

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/sitemap.xml":
            return httpx.Response(200, content=_read("sitemap_index.xml"))
        if path == "/sitemap_products_1.xml":
            return httpx.Response(200, content=_sitemap({"missing-from-json": lastmod["value"]}))
        if path.endswith(".js"):
            body = _js_prices("missing-from-json", 1003, prices)
            return httpx.Response(200, content=body)
        return httpx.Response(404)

    created = _run(session, handler)
    assert created.created == 1

    product = "https://www.shilav.co.il/products/missing-from-json"
    registry = make_registry(session)
    plain = add_product(
        session,
        registry,
        chain_slug=SPEC.slug,
        external_id="1003",
        price_agorot=15_000,
        canonical_url=product,
        position=0,
    )
    chosen = add_product(
        session,
        registry,
        chain_slug=SPEC.slug,
        external_id="1003",
        price_agorot=20_000,
        canonical_url=f"{product}?variant=504",
        position=1,
    )
    stranger = add_product(
        session,
        registry,
        chain_slug=SPEC.slug,
        external_id="1003",
        price_agorot=15_000,
        canonical_url=f"{product}?variant=999",
        position=2,
    )
    group = add_product(
        session,
        registry,
        chain_slug=SPEC.slug,
        external_id="1003",
        price_agorot=15_000,
        canonical_url=product,
        position=3,
        group_gift_enabled=True,
        target_agorot=15_000,
    )
    fund = add_envelope(session, registry)
    fund.chain_slug = SPEC.slug
    fund.external_id = "1003"
    fund.price_agorot = 15_000
    session.flush()

    prices[:] = [(503, 16_000), (504, 22_000)]
    lastmod["value"] = "2026-06-01T00:00:00+00:00"
    changed = _run(session, handler)
    applied = apply_catalog_prices(session, changed.changes)
    session.expire_all()

    assert applied == 2
    assert plain.price_agorot == 16_000
    assert chosen.price_agorot == 22_000
    assert stranger.price_agorot == 15_000
    assert group.price_agorot == 15_000
    assert group.target_agorot == 15_000
    assert fund.price_agorot == 15_000
    assert fund.kind == "fund"


def _run(
    session: Session,
    handler: object,
    *,
    threshold: int = 250,
    sleeper: Callable[[float], None] | None = None,
    clock: Callable[[], float] | None = None,
):
    client = PoliteClient(
        transport=httpx.MockTransport(handler),
        min_interval=0,
        sleeper=sleeper or (lambda _delay: None),
        clock=clock,
    )
    try:
        return sync_chain(session, SPEC, client=client, json_page_threshold=threshold)
    finally:
        client.close()


def _disk(request: httpx.Request, *, product_sitemap: bytes | None = None) -> httpx.Response:
    path = request.url.path
    if path == "/sitemap.xml":
        return httpx.Response(200, content=_read("sitemap_index.xml"))
    if path == "/sitemap_products_1.xml":
        body = product_sitemap if product_sitemap is not None else _read("sitemap_products_1.xml")
        return httpx.Response(200, content=body)
    if path == "/products.json":
        page = request.url.params.get("page", "1")
        name = "products_page_1.json" if page == "1" else "products_page_2.json"
        return httpx.Response(200, content=_read(name))
    if path == "/products/missing-from-json.js":
        return httpx.Response(200, content=_read("only-js.js"))
    return httpx.Response(404)


def _read(name: str) -> bytes:
    return (ROOT / name).read_bytes()


def _sitemap(lastmods: dict[str, str]) -> bytes:
    urls = []
    for handle, lastmod in lastmods.items():
        urls.append(
            "<url>"
            f"<loc>https://www.shilav.co.il/products/{handle}</loc>"
            f"<lastmod>{lastmod}</lastmod>"
            "</url>"
        )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + "".join(urls)
        + "</urlset>"
    )
    return xml.encode()


def _js_prices(handle: str, external_id: int, prices: list[tuple[int, int]]) -> bytes:
    raw = json.loads(_read("only-js.js"))
    raw["id"] = external_id
    raw["handle"] = handle
    raw["title"] = handle
    raw["variants"] = [
        {
            "id": variant_id,
            "title": "Default Title",
            "price": price,
            "compare_at_price": None,
            "sku": "JS",
        }
        for variant_id, price in prices
    ]
    return json.dumps(raw).encode()


def _js(handle: str, external_id: int, price: int) -> bytes:
    raw = json.loads(_read("only-js.js"))
    raw["id"] = external_id
    raw["handle"] = handle
    raw["title"] = handle
    raw["variants"][0]["price"] = price
    return json.dumps(raw).encode()


_KEEPERS = tuple(f"keep-{index}" for index in range(5))
_KEEPER_LASTMOD = "2026-01-01T00:00:00+00:00"


def _with_keepers(extra: dict[str, str]) -> dict[str, str]:
    listed = {handle: _KEEPER_LASTMOD for handle in _KEEPERS}
    listed.update(extra)
    return listed


def _seed_visible_outsider(session: Session) -> tuple[Chain, CatalogItem]:
    """Seed keep-0..4 and extra-gone. A sitemap of only the keepers would remove extra-gone."""
    chain = Chain(slug=SPEC.slug, name_he=SPEC.name_he, site_url=SPEC.origin)
    session.add(chain)
    session.flush()
    for index, handle in enumerate(_KEEPERS):
        _live_row(session, chain.id, f"91{index:02d}", handle)
    gone = _live_row(session, chain.id, "9199", "extra-gone")
    session.flush()
    return chain, gone


def _live_row(session: Session, chain_id: object, external_id: str, handle: str) -> CatalogItem:
    row = CatalogItem(
        chain_id=chain_id,
        external_id=external_id,
        handle=handle,
        title=handle,
        category="other",
        price_agorot=3_000,
        canonical_url=f"https://www.shilav.co.il/products/{handle}",
        image_url="https://cdn.shopify.com/s/files/1/x.jpg",
        source_updated_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    session.add(row)
    return row


def _rows(session: Session) -> dict[str, CatalogItem]:
    ids = ["1001", "1002", "1003", "2001", "2002"]
    rows = session.scalars(
        select(CatalogItem)
        .join(Chain, Chain.id == CatalogItem.chain_id)
        .where(Chain.slug == SPEC.slug, CatalogItem.external_id.in_(ids))
    ).all()
    return {row.external_id: row for row in rows}
