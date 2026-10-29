"""Bare urls get the first price; ?variant= gets that variant. Group gifts stay put."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.catalog.sync.types import PriceChange

_BATCH = 1000


def apply_catalog_prices(
    session: Session,
    changes: list[PriceChange] | tuple[PriceChange, ...],
) -> int:
    chosen: dict[tuple[str, str], PriceChange] = {}
    for change in changes:
        if change.new_price_agorot <= 0:
            continue
        chosen[(change.chain_slug, change.external_id)] = change
    pending = list(chosen.values())
    applied = 0
    for start in range(0, len(pending), _BATCH):
        chunk = pending[start : start + _BATCH]
        applied += _apply_default_batch(session, chunk)
        applied += _apply_variant_batch(session, chunk)
    return applied


def _apply_default_batch(session: Session, changes: list[PriceChange]) -> int:
    if not changes:
        return 0
    values, params = _triples(
        [
            (change.chain_slug, change.external_id, change.new_price_agorot)
            for change in changes
        ]
    )
    statement = text(
        "UPDATE registry_items AS ri "
        "SET price_agorot = src.price_agorot, updated_at = CURRENT_TIMESTAMP "
        f"FROM (VALUES {values}) AS src(chain_slug, external_id, price_agorot) "
        "WHERE ri.chain_slug = src.chain_slug "
        "AND ri.external_id = src.external_id "
        "AND ri.kind = 'product' "
        "AND ri.group_gift_enabled = false "
        "AND (ri.canonical_url IS NULL OR ri.canonical_url !~ 'variant=[0-9]+') "
        "AND ri.price_agorot IS DISTINCT FROM src.price_agorot "
        "RETURNING ri.id"
    )
    return len(session.execute(statement, params).all())


def _apply_variant_batch(session: Session, changes: list[PriceChange]) -> int:
    rows: dict[tuple[str, str, str], int] = {}
    for change in changes:
        for variant in change.variants:
            rows[(change.chain_slug, change.external_id, variant.id)] = variant.price_agorot
    if not rows:
        return 0
    values: list[str] = []
    params: dict[str, object] = {}
    for index, ((slug, external, variant_id), price) in enumerate(rows.items()):
        values.append(
            f"(CAST(:slug_{index} AS varchar), CAST(:ext_{index} AS varchar), "
            f"CAST(:var_{index} AS varchar), CAST(:price_{index} AS integer))"
        )
        params[f"slug_{index}"] = slug
        params[f"ext_{index}"] = external
        params[f"var_{index}"] = variant_id
        params[f"price_{index}"] = price
    joined = ", ".join(values)
    statement = text(
        "UPDATE registry_items AS ri "
        "SET price_agorot = src.price_agorot, updated_at = CURRENT_TIMESTAMP "
        f"FROM (VALUES {joined}) AS src(chain_slug, external_id, variant_id, price_agorot) "
        "WHERE ri.chain_slug = src.chain_slug "
        "AND ri.external_id = src.external_id "
        "AND substring(ri.canonical_url from 'variant=([0-9]+)') = src.variant_id "
        "AND ri.kind = 'product' "
        "AND ri.group_gift_enabled = false "
        "AND ri.price_agorot IS DISTINCT FROM src.price_agorot "
        "RETURNING ri.id"
    )
    return len(session.execute(statement, params).all())


def _triples(rows: list[tuple[str, str, int]]) -> tuple[str, dict[str, object]]:
    values: list[str] = []
    params: dict[str, object] = {}
    for index, (slug, external, price) in enumerate(rows):
        values.append(
            f"(CAST(:slug_{index} AS varchar), CAST(:ext_{index} AS varchar), "
            f"CAST(:price_{index} AS integer))"
        )
        params[f"slug_{index}"] = slug
        params[f"ext_{index}"] = external
        params[f"price_{index}"] = price
    return ", ".join(values), params
