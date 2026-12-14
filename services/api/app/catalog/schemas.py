"""What the add-item screen sees of a chain's catalog."""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

WireModel = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class CatalogFamilyMember(BaseModel):
    model_config = WireModel

    id: UUID
    external_id: str
    title: str
    source_title: str | None
    price_agorot: int
    image_url: str | None
    canonical_url: str


class CatalogResult(BaseModel):
    model_config = WireModel

    id: UUID
    external_id: str
    title: str
    source_title: str | None
    category: Literal["linens", "feeding", "mobility", "bath", "clothing", "toys", "other"]
    price_agorot: int
    compare_at_agorot: int | None
    image_url: str | None
    canonical_url: str
    chain_slug: str
    chain_name_he: str
    vendor: str | None
    subcategory: str | None = None
    #: The same product in other colours (D66 families); empty when there is one.
    family: list[CatalogFamilyMember] = []


class CatalogChainFacet(BaseModel):
    model_config = WireModel

    slug: str
    name_he: str
    count: int


class CatalogValueFacet(BaseModel):
    model_config = WireModel

    value: str
    #: Brands only: `value` is the brand key, `label` the vendor text shown for it.
    label: str | None = None
    count: int


class CatalogPriceBand(BaseModel):
    """`min_agorot` inclusive, `max_agorot` exclusive; the search `band` param applies it."""

    model_config = WireModel

    value: Literal["low", "mid", "high"]
    min_agorot: int | None
    max_agorot: int | None
    count: int


class CatalogFacets(BaseModel):
    model_config = WireModel

    chains: list[CatalogChainFacet]
    categories: list[CatalogValueFacet]
    vendors: list[CatalogValueFacet]
    subcategories: list[CatalogValueFacet] = []
    #: Only inside a subcategory that declares title facets.
    title_facets: list[CatalogValueFacet] = []
    #: Only inside a subcategory: its price tertiles.
    price_bands: list[CatalogPriceBand] = []


class CatalogPage(BaseModel):
    model_config = WireModel

    results: list[CatalogResult]
    #: Total matches, so the screen can say "more than this" honestly.
    total: int
    facets: CatalogFacets
    #: The subcategory the query names, with its size, for a jump chip.
    subcategory_hint: CatalogValueFacet | None = None


CatalogSort = Literal["relevance", "price_asc", "price_desc"]


StrictWire = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")

CategoryName = Literal["linens", "feeding", "mobility", "bath", "clothing", "toys"]

UnresolvedReason = Literal[
    "unknown_host",
    "not_product",
    "not_https",
    "fetch_failed",
    "bad_document",
    "missing_price",
]


class ResolveRequest(BaseModel):
    model_config = StrictWire

    url: str = Field(min_length=1, max_length=4000)


class ResolveVariantOption(BaseModel):
    model_config = WireModel

    id: str
    label: str
    price_agorot: int
    image_url: str | None


class ResolveProduct(BaseModel):
    model_config = WireModel

    outcome: Literal["product"]
    chain_slug: str
    chain_name_he: str
    external_id: str
    title: str
    source_title: str | None
    category: CategoryName | None
    image_url: str | None
    price_agorot: int
    canonical_url: str
    variant_id: str | None


class ResolveNeedsVariant(BaseModel):
    model_config = WireModel

    outcome: Literal["needsVariant"]
    chain_slug: str
    chain_name_he: str
    external_id: str
    title: str
    source_title: str | None
    category: CategoryName | None
    image_url: str | None
    canonical_url: str
    variants: list[ResolveVariantOption] = Field(min_length=1)


class ResolveUnresolved(BaseModel):
    model_config = WireModel

    outcome: Literal["unresolved"]
    reason: UnresolvedReason
    url: str


ResolveResult = Annotated[
    ResolveProduct | ResolveNeedsVariant | ResolveUnresolved,
    Field(discriminator="outcome"),
]
