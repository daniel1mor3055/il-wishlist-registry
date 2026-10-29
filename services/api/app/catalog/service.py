"""Catalog search.

Matches stay `ILIKE`, which the trigram GIN index can serve. Relevance orders
by similarity, then price, then id. Price sorts tie-break on id. Removed
products stay in the table and out of the results. Each facet counts the
current query with every other filter applied and its own dimension left off.
"""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.catalog.models import CatalogItem, Chain
from app.catalog.schemas import (
    CatalogChainFacet,
    CatalogFacets,
    CatalogPage,
    CatalogResult,
    CatalogSort,
    CatalogValueFacet,
)

MAX_LIMIT = 48
VENDOR_CAP = 40


def search_catalog(
    session: Session,
    *,
    query: str | None = None,
    category: str | None = None,
    chains: list[str] | None = None,
    vendors: list[str] | None = None,
    price_min: int | None = None,
    price_max: int | None = None,
    on_sale: bool = False,
    sort: CatalogSort = "relevance",
    offset: int = 0,
    limit: int = 24,
) -> CatalogPage:
    limit = max(1, min(limit, MAX_LIMIT))
    offset = max(0, offset)
    term = query.strip() if query else ""
    chain_list = list(chains or [])
    vendor_list = list(vendors or [])
    shared = dict(
        term=term,
        category=category,
        chains=chain_list,
        vendors=vendor_list,
        price_min=price_min,
        price_max=price_max,
        on_sale=on_sale,
    )
    matched = _conditions(**shared)

    rows = session.execute(
        _joined(CatalogItem, Chain.slug, Chain.name_he)
        .where(*matched)
        .order_by(*_order(sort, term))
        .offset(offset)
        .limit(limit)
    ).all()
    total = session.scalar(_joined(func.count()).where(*matched)) or 0

    return CatalogPage(
        results=[
            CatalogResult(
                id=item.id,
                title=item.title,
                source_title=item.source_title,
                category=item.category,
                price_agorot=item.price_agorot,
                compare_at_agorot=item.compare_at_agorot,
                image_url=item.image_url,
                canonical_url=item.canonical_url,
                chain_slug=chain_slug,
                chain_name_he=chain_name,
                vendor=item.vendor,
            )
            for item, chain_slug, chain_name in rows
        ],
        total=total,
        facets=CatalogFacets(
            chains=_chain_facet(session, _conditions(**shared, skip="chain"), chain_list),
            categories=_category_facet(session, _conditions(**shared, skip="category")),
            vendors=_vendor_facet(session, _conditions(**shared, skip="vendor"), vendor_list),
        ),
    )


def _joined(*columns: object):
    return (
        select(*columns).select_from(CatalogItem).join(Chain, Chain.id == CatalogItem.chain_id)
    )


def _conditions(
    *,
    term: str,
    category: str | None,
    chains: list[str],
    vendors: list[str],
    price_min: int | None,
    price_max: int | None,
    on_sale: bool,
    skip: str | None = None,
) -> list:
    conds: list = [CatalogItem.removed_at.is_(None)]
    if term:
        # Matches the retailer's full title too: typed words often live there.
        needle = f"%{term}%"
        conds.append(
            or_(
                CatalogItem.title.ilike(needle),
                CatalogItem.source_title.ilike(needle),
                CatalogItem.vendor.ilike(needle),
            )
        )
    if category and skip != "category":
        conds.append(CatalogItem.category == category)
    if chains and skip != "chain":
        conds.append(Chain.slug.in_(chains))
    if vendors and skip != "vendor":
        lowered = [vendor.lower() for vendor in vendors]
        conds.append(func.lower(func.trim(CatalogItem.vendor)).in_(lowered))
    if price_min is not None:
        conds.append(CatalogItem.price_agorot >= price_min)
    if price_max is not None:
        conds.append(CatalogItem.price_agorot <= price_max)
    if on_sale:
        conds.append(CatalogItem.compare_at_agorot > CatalogItem.price_agorot)
    return conds


def _order(sort: CatalogSort, term: str) -> tuple:
    if sort == "price_desc":
        return (CatalogItem.price_agorot.desc(), CatalogItem.id)
    if sort == "price_asc" or not term:
        return (CatalogItem.price_agorot, CatalogItem.id)
    rank = func.greatest(
        func.similarity(CatalogItem.title, term),
        func.similarity(func.coalesce(CatalogItem.source_title, ""), term),
        func.similarity(func.coalesce(CatalogItem.vendor, ""), term),
    )
    return (rank.desc(), CatalogItem.price_agorot, CatalogItem.id)


def _chain_facet(
    session: Session, conds: list, selected: list[str]
) -> list[CatalogChainFacet]:
    rows = session.execute(
        _joined(Chain.slug, Chain.name_he, func.count())
        .where(*conds)
        .group_by(Chain.slug, Chain.name_he)
        .order_by(func.count().desc(), Chain.slug)
    ).all()
    ordered = [(slug, name, count) for slug, name, count in rows]
    present = {slug for slug, _, _ in ordered}
    missing = [slug for slug in selected if slug not in present]
    if missing:
        names = {
            slug: name
            for slug, name in session.execute(
                select(Chain.slug, Chain.name_he).where(Chain.slug.in_(missing))
            ).all()
        }
        for slug in missing:
            if slug in names:
                ordered.append((slug, names[slug], 0))
    return [
        CatalogChainFacet(slug=slug, name_he=name, count=count) for slug, name, count in ordered
    ]


def _category_facet(session: Session, conds: list) -> list[CatalogValueFacet]:
    rows = session.execute(
        _joined(CatalogItem.category, func.count())
        .where(*conds)
        .group_by(CatalogItem.category)
        .order_by(func.count().desc(), CatalogItem.category)
    ).all()
    return [CatalogValueFacet(value=value, count=count) for value, count in rows]


def _vendor_facet(
    session: Session, conds: list, selected: list[str]
) -> list[CatalogValueFacet]:
    label = func.min(func.trim(CatalogItem.vendor))
    key = func.lower(func.trim(CatalogItem.vendor))
    counted = func.count()
    grouped = (
        _joined(label.label("value"), key.label("key"), counted.label("n"))
        .where(*conds)
        .where(func.length(func.trim(CatalogItem.vendor)) > 0)
        .group_by(key)
    )
    top = [
        (value, key_value, count)
        for value, key_value, count in session.execute(
            grouped.order_by(counted.desc(), label).limit(VENDOR_CAP)
        ).all()
    ]
    found = {key_value for _value, key_value, _count in top}
    wanted: list[tuple[str, str]] = []
    seen: set[str] = set()
    for raw in selected:
        lowered = raw.strip().lower()
        if not lowered or lowered in seen:
            continue
        seen.add(lowered)
        wanted.append((lowered, raw.strip()))
    missing = [(lowered, raw) for lowered, raw in wanted if lowered not in found]
    extras: list[tuple[str, int]] = []
    if missing:
        keys = [lowered for lowered, _raw in missing]
        extra_rows = {
            key_value: (value, count)
            for value, key_value, count in session.execute(
                grouped.where(key.in_(keys)).order_by(counted.desc(), label)
            ).all()
        }
        for lowered, raw in missing:
            row = extra_rows.get(lowered)
            extras.append((raw, 0) if row is None else (row[0], row[1]))
    facets = [CatalogValueFacet(value=value, count=count) for value, _key_value, count in top]
    facets.extend(CatalogValueFacet(value=value, count=count) for value, count in extras)
    return facets
