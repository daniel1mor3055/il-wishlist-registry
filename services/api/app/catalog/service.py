"""Catalog search.

Matches stay `ILIKE`, which the trigram GIN index can serve. A query orders by
similarity, then price, then id, so the order does not reshuffle between
keystrokes. Products the sync has marked removed stay in the table and out of
the results.
"""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.catalog.models import CatalogItem, Chain
from app.catalog.schemas import CatalogPage, CatalogResult

MAX_LIMIT = 48


def search_catalog(
    session: Session,
    *,
    query: str | None = None,
    category: str | None = None,
    chain: str | None = None,
    limit: int = 24,
) -> CatalogPage:
    limit = max(1, min(limit, MAX_LIMIT))

    stmt = select(CatalogItem, Chain.slug, Chain.name_he).join(
        Chain, Chain.id == CatalogItem.chain_id
    )
    counter = (
        select(func.count()).select_from(CatalogItem).join(Chain, Chain.id == CatalogItem.chain_id)
    )
    visible = CatalogItem.removed_at.is_(None)
    stmt = stmt.where(visible)
    counter = counter.where(visible)

    if query and query.strip():
        # Matches the retailer's full title too: the words a couple types
        # ("אורגני", a brand) often live there rather than in the short title.
        term = query.strip()
        needle = f"%{term}%"
        where = or_(
            CatalogItem.title.ilike(needle),
            CatalogItem.source_title.ilike(needle),
            CatalogItem.vendor.ilike(needle),
        )
        stmt = stmt.where(where)
        counter = counter.where(where)
        rank = func.greatest(
            func.similarity(CatalogItem.title, term),
            func.similarity(func.coalesce(CatalogItem.source_title, ""), term),
            func.similarity(func.coalesce(CatalogItem.vendor, ""), term),
        )
        stmt = stmt.order_by(rank.desc(), CatalogItem.price_agorot, CatalogItem.id)
    else:
        stmt = stmt.order_by(CatalogItem.price_agorot, CatalogItem.id)
    if category:
        stmt = stmt.where(CatalogItem.category == category)
        counter = counter.where(CatalogItem.category == category)
    if chain:
        stmt = stmt.where(Chain.slug == chain)
        counter = counter.where(Chain.slug == chain)

    stmt = stmt.limit(limit)

    rows = session.execute(stmt).all()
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
        total=session.execute(counter).scalar_one(),
    )
