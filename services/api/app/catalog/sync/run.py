"""Fetch one chain and upsert it. A failed sitemap does not remove products."""

from __future__ import annotations

import json
import logging
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from typing import Literal
from urllib.parse import quote

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.catalog.models import CatalogItem, Chain
from app.catalog.sync.chains import ChainSpec
from app.catalog.sync.http import FetchError, PoliteClient, RateLimitedError
from app.catalog.sync.parse import (
    entries_from_locs,
    parse_js_document,
    parse_locs,
    parse_products_document,
)
from app.catalog.sync.types import ParsedProduct, PriceChange, SitemapEntry, SitemapLoad, SyncResult
from app.catalog.sync.upsert import (
    RemovalRefusal,
    apply_product,
    load_existing,
    mark_removed,
    removal_refusal,
)

logger = logging.getLogger(__name__)

JSON_PAGE_THRESHOLD = 250
_MAX_JSON_PAGES = 80
_MAX_RATE_LIMITED_IN_A_ROW = 3
CHAIN_BUDGET_SECONDS = 20 * 60

_Stop = Literal["budget", "rate_limited"]


def sync_chain(
    session: Session,
    spec: ChainSpec,
    *,
    client: PoliteClient,
    json_page_threshold: int = JSON_PAGE_THRESHOLD,
) -> SyncResult:
    deadline = client._clock() + CHAIN_BUDGET_SECONDS
    sitemap = load_sitemap(client, spec)
    if not sitemap.ok:
        return SyncResult(0, 0, 0, 0, (), sitemap.error or "sitemap failed")
    if not sitemap.entries:
        return SyncResult(0, 0, 0, 0, (), "refusing removals: empty product sitemap")

    seen_at = datetime.now(UTC)
    chain = _ensure_chain(session, spec)
    by_handle, by_external = load_existing(session, chain.id)
    needed: list[SitemapEntry] = []
    for entry in sitemap.entries:
        row = by_handle.get(entry.handle)
        if row is not None:
            row.last_seen_at = seen_at
            row.removed_at = None
        if _needs_fetch(row, entry):
            needed.append(entry)

    parsed, stop = _fetch_needed(
        client, spec, needed, json_page_threshold, deadline
    )
    created = 0
    updated = 0
    changes: list[PriceChange] = []
    for entry, product in parsed:
        status, change = apply_product(
            session,
            chain,
            product,
            lastmod=entry.lastmod,
            seen_at=seen_at,
            by_external=by_external,
        )
        if status == "created":
            created += 1
        elif status == "updated":
            updated += 1
        if change is not None:
            changes.append(change)

    session.flush()
    if stop == "budget":
        logger.warning("catalog sync for %s stopped: time budget exceeded", spec.slug)
        return SyncResult(
            len(parsed), created, updated, 0, tuple(changes), "chain time budget exceeded"
        )
    if stop == "rate_limited":
        logger.warning(
            "catalog sync for %s stopped: rate limited after %s products", spec.slug, len(parsed)
        )
        error = f"rate limited: gave up after {len(parsed)} products"
        return SyncResult(len(parsed), created, updated, 0, tuple(changes), error)
    seen = {entry.handle for entry in sitemap.entries}
    refusal = removal_refusal(session, chain.id, seen)
    if refusal:
        _log_refusal(spec.slug, refusal)
        return SyncResult(len(parsed), created, updated, 0, tuple(changes), refusal.message)
    removed = mark_removed(session, chain.id, seen, seen_at)
    return SyncResult(len(parsed), created, updated, removed, tuple(changes), None)


def _log_refusal(slug: str, refusal: RemovalRefusal) -> None:
    if refusal.empty_sitemap:
        logger.warning("catalog sync for %s refused removals: empty product sitemap", slug)
    else:
        logger.warning(
            "catalog sync for %s refused removals: %s of %s live rows",
            slug,
            refusal.missing,
            refusal.live,
        )


def load_sitemap(client: PoliteClient, spec: ChainSpec) -> SitemapLoad:
    try:
        index = client.get(f"{spec.origin}/sitemap.xml")
    except FetchError as exc:
        return SitemapLoad(False, (), f"sitemap fetch failed: {exc}")
    if index.status_code != 200:
        return SitemapLoad(False, (), f"sitemap status {index.status_code}")
    try:
        locs = parse_locs(index.content)
    except ET.ParseError:
        return SitemapLoad(False, (), "sitemap xml")

    map_urls = [loc for loc, _last in locs if "sitemap_products" in loc]
    if not map_urls:
        entries = _dedupe(entries_from_locs(locs))
        if not entries:
            return SitemapLoad(False, (), "sitemap had no products")
        return SitemapLoad(True, entries, None)

    collected: list[SitemapEntry] = []
    for map_url in map_urls:
        try:
            page = client.get(map_url)
        except FetchError as exc:
            return SitemapLoad(False, (), f"sitemap fetch failed: {exc}")
        if page.status_code != 200:
            return SitemapLoad(False, (), f"sitemap status {page.status_code}")
        try:
            nested = parse_locs(page.content)
        except ET.ParseError:
            return SitemapLoad(False, (), "sitemap xml")
        collected.extend(entries_from_locs(nested))
    return SitemapLoad(True, _dedupe(collected), None)


def _fetch_needed(
    client: PoliteClient,
    spec: ChainSpec,
    needed: list[SitemapEntry],
    threshold: int,
    deadline: float,
) -> tuple[list[tuple[SitemapEntry, ParsedProduct]], _Stop | None]:
    if not needed:
        return [], None
    found: dict[str, ParsedProduct] = {}
    if len(needed) > threshold:
        failed = _fill_from_json(client, spec, found)
        pending = [entry for entry in needed if entry.handle not in found]
        if failed and pending:
            logger.info(
                "products.json unavailable; falling back to js for %s handles",
                len(pending),
            )
    else:
        pending = list(needed)
    limited = False
    budget = False
    streak = 0
    for entry in pending:
        if client._clock() >= deadline:
            budget = True
            break
        try:
            product = _fetch_js(client, spec, entry.handle)
        except RateLimitedError:
            streak += 1
            if streak >= _MAX_RATE_LIMITED_IN_A_ROW:
                limited = True
                break
            continue
        streak = 0
        if product is not None:
            found[entry.handle] = product
    parsed = [(entry, found[entry.handle]) for entry in needed if entry.handle in found]
    if budget:
        return parsed, "budget"
    if limited:
        return parsed, "rate_limited"
    return parsed, None


def _fill_from_json(client: PoliteClient, spec: ChainSpec, found: dict[str, ParsedProduct]) -> bool:
    for page in range(1, _MAX_JSON_PAGES + 1):
        url = f"{spec.origin}/products.json?limit=250&page={page}"
        try:
            response = client.get(url)
        except FetchError:
            return True
        if response.status_code != 200:
            return True
        try:
            batch = parse_products_document(json.loads(response.content), spec)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return True
        if not batch:
            return False
        for product in batch:
            found[product.handle] = product
    return False


def _fetch_js(client: PoliteClient, spec: ChainSpec, handle: str) -> ParsedProduct | None:
    quoted = quote(handle, safe="-_")
    try:
        response = client.get(f"{spec.origin}/products/{quoted}.js")
    except RateLimitedError:
        raise
    except FetchError:
        return None
    if response.status_code != 200:
        return None
    try:
        payload = json.loads(response.content)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    return parse_js_document(payload, spec, handle)


def _ensure_chain(session: Session, spec: ChainSpec) -> Chain:
    chain = session.scalar(select(Chain).where(Chain.slug == spec.slug))
    if chain is None:
        chain = Chain(slug=spec.slug, name_he=spec.name_he, site_url=spec.origin)
        session.add(chain)
        session.flush()
    return chain


def _needs_fetch(row: CatalogItem | None, entry: SitemapEntry) -> bool:
    if row is None or entry.lastmod is None or row.source_updated_at is None:
        return True
    stored = row.source_updated_at
    if stored.tzinfo is None:
        stored = stored.replace(tzinfo=UTC)
    return entry.lastmod > stored


def _dedupe(entries: list[SitemapEntry]) -> tuple[SitemapEntry, ...]:
    by_handle: dict[str, SitemapEntry] = {}
    for entry in entries:
        current = by_handle.get(entry.handle)
        if current is None or _newer(entry, current):
            by_handle[entry.handle] = entry
    return tuple(by_handle.values())


def _newer(entry: SitemapEntry, current: SitemapEntry) -> bool:
    if entry.lastmod is None:
        return False
    if current.lastmod is None:
        return True
    return entry.lastmod > current.lastmod
