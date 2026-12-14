"""Values the catalog sync hands to the price applier."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class SitemapEntry:
    handle: str
    lastmod: datetime | None


@dataclass(frozen=True)
class ParsedProduct:
    external_id: str
    handle: str
    title: str
    source_title: str | None
    product_type: str | None
    tags: list[str]
    category: str
    price_agorot: int
    compare_at_agorot: int | None
    canonical_url: str
    image_url: str | None
    vendor: str | None
    sku: str | None
    variants: list[dict[str, object]]


@dataclass(frozen=True)
class VariantPrice:
    id: str
    price_agorot: int
    compare_at: int | None


@dataclass(frozen=True)
class PriceChange:
    chain_slug: str
    external_id: str
    #: First positive variant. Items with no `variant=` query use this price.
    variant_id: str | None
    new_price_agorot: int
    new_compare_at: int | None
    variants: tuple[VariantPrice, ...]


@dataclass(frozen=True)
class SyncResult:
    fetched: int
    created: int
    updated: int
    removed: int
    changes: tuple[PriceChange, ...]
    error: str | None


@dataclass(frozen=True)
class SitemapLoad:
    ok: bool
    entries: tuple[SitemapEntry, ...]
    error: str | None
