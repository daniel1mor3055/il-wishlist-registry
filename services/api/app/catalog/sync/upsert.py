"""Upsert one catalog row and stamp products the sitemap no longer lists."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.catalog.models import CatalogItem, Chain
from app.catalog.sync.types import ParsedProduct, PriceChange, VariantPrice


def load_existing(
    session: Session, chain_id: object
) -> tuple[dict[str, CatalogItem], dict[str, CatalogItem]]:
    rows = session.scalars(select(CatalogItem).where(CatalogItem.chain_id == chain_id)).all()
    by_handle = {row.handle: row for row in rows if row.handle}
    by_external = {row.external_id: row for row in rows}
    return by_handle, by_external


def apply_product(
    session: Session,
    chain: Chain,
    product: ParsedProduct,
    *,
    lastmod: datetime | None,
    seen_at: datetime,
    by_external: dict[str, CatalogItem],
) -> tuple[str, PriceChange | None]:
    payload = {
        "handle": product.handle,
        "product_type": product.product_type,
        "tags": product.tags,
        "variants": product.variants,
        "title": product.title,
        "source_title": product.source_title,
        "category": product.category,
        "price_agorot": product.price_agorot,
        "compare_at_agorot": product.compare_at_agorot,
        "canonical_url": product.canonical_url,
        "image_url": product.image_url,
        "vendor": product.vendor,
        "sku": product.sku,
    }
    row = by_external.get(product.external_id)
    if row is None:
        row = CatalogItem(
            chain_id=chain.id,
            external_id=product.external_id,
            source_updated_at=lastmod,
            last_seen_at=seen_at,
            removed_at=None,
            **payload,
        )
        session.add(row)
        by_external[product.external_id] = row
        return "created", _change(chain.slug, product)
    previous_price = row.price_agorot
    previous_variants = _variant_signature(row.variants)
    was_removed = row.removed_at is not None
    changed = was_removed or row.source_updated_at != lastmod
    for key, value in payload.items():
        if getattr(row, key) != value:
            setattr(row, key, value)
            changed = True
    row.source_updated_at = lastmod
    row.last_seen_at = seen_at
    row.removed_at = None
    price_moved = previous_price != product.price_agorot or previous_variants != _variant_signature(
        product.variants
    )
    change = _change(chain.slug, product) if price_moved else None
    return ("updated" if changed else "same", change)


@dataclass(frozen=True)
class RemovalRefusal:
    missing: int
    live: int
    empty_sitemap: bool = False

    @property
    def message(self) -> str:
        if self.empty_sitemap:
            return "refusing removals: empty product sitemap"
        return f"refusing removals: would remove {self.missing} of {self.live} live rows"


def removal_refusal(session: Session, chain_id: object, seen: set[str]) -> RemovalRefusal | None:
    """Empty sitemaps and large drops are not evidence the store deleted the rows."""
    live_rows = (
        CatalogItem.chain_id == chain_id,
        CatalogItem.removed_at.is_(None),
    )
    live = session.scalar(select(func.count()).select_from(CatalogItem).where(*live_rows)) or 0
    if not seen:
        return RemovalRefusal(live, live, empty_sitemap=True)
    missing = session.scalar(
        select(func.count())
        .select_from(CatalogItem)
        .where(
            *live_rows,
            or_(CatalogItem.handle.is_(None), CatalogItem.handle.not_in(sorted(seen))),
        )
    ) or 0
    if missing and missing * 5 > live:
        return RemovalRefusal(missing, live)
    return None


def mark_removed(session: Session, chain_id: object, seen: set[str], now: datetime) -> int:
    stmt = update(CatalogItem).where(
        CatalogItem.chain_id == chain_id,
        CatalogItem.removed_at.is_(None),
    )
    if seen:
        missing = or_(CatalogItem.handle.is_(None), CatalogItem.handle.not_in(sorted(seen)))
        stmt = stmt.where(missing)
    stmt = stmt.values(removed_at=now).returning(CatalogItem.id)
    return len(session.execute(stmt).all())


def _change(chain_slug: str, product: ParsedProduct) -> PriceChange:
    variants = _variant_prices(product.variants)
    first = variants[0] if variants else None
    return PriceChange(
        chain_slug=chain_slug,
        external_id=product.external_id,
        variant_id=first.id if first is not None else None,
        new_price_agorot=product.price_agorot,
        new_compare_at=product.compare_at_agorot,
        variants=variants,
    )


def _variant_prices(variants: object) -> tuple[VariantPrice, ...]:
    prices: list[VariantPrice] = []
    if not isinstance(variants, list):
        return ()
    for item in variants:
        if not isinstance(item, dict):
            continue
        variant_id = item.get("id")
        price = item.get("priceAgorot")
        compare = item.get("compareAtAgorot")
        if not isinstance(variant_id, str) or not isinstance(price, int) or price <= 0:
            continue
        prices.append(
            VariantPrice(
                id=variant_id,
                price_agorot=price,
                compare_at=compare if isinstance(compare, int) else None,
            )
        )
    return tuple(prices)


def _variant_signature(variants: object) -> tuple[tuple[str, int, int | None], ...]:
    return tuple(
        (item.id, item.price_agorot, item.compare_at) for item in _variant_prices(variants)
    )
