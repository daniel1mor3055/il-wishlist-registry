"""Catalog search, for the couple only.

Behind a session even though the data is a public retailer's catalog. Not
because the rows are secret, but because an open, unthrottled search endpoint
over scraped data is a thing other people will point tools at, and there is no
reason to offer it.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, status

from app.catalog.resolve import ProductFetcherDep, resolve_paste
from app.catalog.schemas import (
    CatalogPage,
    CatalogSort,
    ResolveRequest,
    ResolveResult,
)
from app.catalog.service import search_catalog
from app.deps import CurrentCouple, DbSessionDep

router = APIRouter(prefix="/api/v1/catalog", tags=["catalog"])

_MAX_CHAINS = 10
_MAX_VENDORS = 20
_MAX_CHAIN_LEN = 40
_MAX_VENDOR_LEN = 120


@router.get("/search", response_model=CatalogPage)
def search(
    couple: CurrentCouple,
    session: DbSessionDep,
    q: Annotated[str | None, Query(max_length=80)] = None,
    category: Annotated[str | None, Query(max_length=20)] = None,
    subcategory: Annotated[str | None, Query(max_length=40)] = None,
    facet: Annotated[str | None, Query(max_length=40)] = None,
    chain: Annotated[list[str] | None, Query()] = None,
    vendor: Annotated[list[str] | None, Query()] = None,
    price_min: Annotated[int | None, Query(ge=0)] = None,
    price_max: Annotated[int | None, Query(ge=0)] = None,
    on_sale: bool = False,
    band: Literal["low", "mid", "high"] | None = None,
    sort: CatalogSort = "relevance",
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=48)] = 24,
) -> CatalogPage:
    return search_catalog(
        session,
        query=q,
        category=category,
        subcategory=subcategory,
        facet=facet,
        chains=_bounded(chain, limit=_MAX_CHAINS, item_max=_MAX_CHAIN_LEN, casefold=False),
        vendors=_bounded(vendor, limit=_MAX_VENDORS, item_max=_MAX_VENDOR_LEN, casefold=True),
        price_min=price_min,
        price_max=price_max,
        on_sale=on_sale,
        band=band,
        sort=sort,
        offset=offset,
        limit=limit,
    )


@router.post("/resolve", response_model=ResolveResult)
def resolve_product_url(
    body: ResolveRequest,
    couple: CurrentCouple,
    fetch: ProductFetcherDep,
) -> ResolveResult:
    return resolve_paste(body.url, fetch=fetch)


def _bounded(
    values: list[str] | None,
    *,
    limit: int,
    item_max: int,
    casefold: bool,
) -> list[str]:
    raw = values or []
    if len(raw) > limit:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "invalid_filter"},
        )
    cleaned: list[str] = []
    seen: set[str] = set()
    for value in raw:
        if len(value) > item_max:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={"code": "invalid_filter"},
            )
        text = value.strip()
        if not text:
            continue
        key = text.lower() if casefold else text
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(text)
    return cleaned
