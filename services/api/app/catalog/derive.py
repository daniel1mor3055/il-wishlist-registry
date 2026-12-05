"""Derived catalog columns (D66): subcategory, brand, family, model line, rank.

Recomputed from stored fields only, after every sync run, by the seed and by
`npm run catalog:reclassify`, so a mapping change needs no re-harvest.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from dataclasses import dataclass
from functools import cache
from statistics import median

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.catalog.brands import brand_key
from app.catalog.classify import MAPPINGS, category_for, subcategory_for, tokens
from app.catalog.models import CatalogItem, Chain
from app.catalog.taxonomy import BY_KEY, OTHER

#: A title word after which the rest names the colourway.
_COLOUR_SLOT = frozenset(
    {"שלדה", "שלד", "ידית", "צבע", "בצבע", "גוון", "בגוון", "במגוון", "ריפוד", "בריפוד"}
)
#: Words that open an add-on's title rather than the product's.
_ACCESSORY_HEADS = frozenset(
    {
        "מתאם",
        "מתאמים",
        "בסיס",
        "כיסוי",
        "קשת",
        "תיק",
        "ידית",
        "גלגל",
        "גלגלים",
        "כילה",
        "לבובה",
        "מוט",
        "פגוש",
        "מתלה",
        "רצועה",
        "רצועות",
        "ריפוד",
        "כרית",
        "מגן",
        "מחזיק",
        "חלקי",
        "חלק",
        "סט",
    }
)
_FINALS = str.maketrans("ץךםןף", "צכמנפ")
_LATIN_WORD = re.compile(r"^[a-z][a-z0-9-]{2,}$")


@dataclass
class _Row:
    id: object
    chain: str
    product_type: str | None
    tags: list[str] | None
    title: str
    source_title: str | None
    vendor: str | None
    price: int
    subcategory: str = OTHER
    brand: str | None = None
    model: str | None = None


def refresh_derived(session: Session) -> int:
    """Recompute every derived column; returns how many rows changed."""
    rows: list[_Row] = []
    current: dict[object, tuple] = {}
    query = (
        select(CatalogItem, Chain.slug)
        .join(Chain, Chain.id == CatalogItem.chain_id)
        .where(CatalogItem.removed_at.is_(None))
    )
    for item, chain in session.execute(query):
        row = _Row(
            item.id,
            chain,
            item.product_type,
            item.tags,
            item.title,
            item.source_title,
            item.vendor,
            item.price_agorot,
        )
        row.subcategory = subcategory_for(chain, item.product_type, item.title)
        row.brand = brand_key(item.vendor) if item.vendor else None
        row.model = model_key(row.brand, item.title, item.source_title)
        rows.append(row)
        current[item.id] = (
            item.subcategory,
            item.category,
            item.brand_key,
            item.family_key,
            item.model_key,
            item.rank_score,
        )

    scores = _rank(rows)
    changes = []
    for row in rows:
        values = (
            row.subcategory,
            category_for(row.subcategory, row.product_type, row.tags, row.title),
            row.brand,
            family_key(row.chain, row.brand, row.price, row.title),
            row.model,
            scores[row.id],
        )
        if current[row.id] != values:
            changes.append(dict(zip(_COLUMNS, values, strict=True), id=row.id))
    for start in range(0, len(changes), 1000):
        session.execute(update(CatalogItem), changes[start : start + 1000])
    return len(changes)


_COLUMNS = ("subcategory", "category", "brand_key", "family_key", "model_key", "rank_score")


def family_key(chain: str, brand: str | None, price: int, title: str) -> str:
    """Same store, brand, price and title once the colourway is cut off."""
    words = tokens(title.split("|")[0]) or tokens(title)
    stem = words
    for index, word in enumerate(words[1:], start=1):
        if word in _COLOUR_SLOT:
            stem = words[:index]
            break
    colours = colour_words()
    while len(stem) > 1 and stem[-1] in colours:
        stem = stem[:-1]
    raw = f"{chain}|{brand or ''}|{price}|{' '.join(stem)}"
    return hashlib.md5(raw.encode()).hexdigest()[:16]


def model_key(brand: str | None, title: str, source_title: str | None) -> str | None:
    """Brand plus the first Latin model word, e.g. `cybex|priam`."""
    if not brand:
        return None
    brand_words = set(brand.split())
    colours = colour_words()
    for word in tokens(f"{title} {source_title or ''}"):
        if _LATIN_WORD.match(word) and word not in brand_words and word not in colours:
            return f"{brand}|{word}"[:120]
    return None


def _stem(word: str) -> str:
    word = word.translate(_FINALS)
    if len(word) >= 3 and word[-1] in "הת":
        return word[:-1]
    return word


def _rank(rows: list[_Row]) -> dict[object, float]:
    """Higher first: a head-noun match, a model more than one store carries, a middle price."""
    by_sub: dict[str, list[_Row]] = defaultdict(list)
    for row in rows:
        by_sub[row.subcategory].append(row)
    scores: dict[object, float] = {}
    for sub, members in by_sub.items():
        heads = {_stem(term.split()[0]) for term in BY_KEY[sub].terms} if sub in BY_KEY else set()
        chains_per_model: dict[str, set[str]] = defaultdict(set)
        for row in members:
            if row.model:
                chains_per_model[row.model].add(row.chain)
        prices = sorted(row.price for row in members)
        middle = median(prices)
        position = {price: index for index, price in reversed(list(enumerate(prices)))}
        span = max(len(prices) - 1, 1)
        for row in members:
            words = tokens(row.title)
            first = words[0] if words else ""
            percentile = position[row.price] / span
            score = 1 - abs(percentile - 0.5) * 2
            is_head = bool(heads) and _stem(first) in heads
            if is_head:
                score += 1
            if row.model and len(chains_per_model[row.model]) > 1:
                score += 0.3
            if (first in _ACCESSORY_HEADS and not is_head) or row.price < middle * 0.25:
                score -= 2
            scores[row.id] = round(score, 4)
    return scores


@cache
def colour_words() -> frozenset[str]:
    path = MAPPINGS / "colours.txt"
    if not path.exists():
        return frozenset()
    lines = path.read_text(encoding="utf-8").splitlines()
    return frozenset(line.strip().lower() for line in lines if line.strip())


def main() -> int:
    from app.db import SessionFactory

    with SessionFactory() as session:
        changed = refresh_derived(session)
        session.commit()
    print(f"reclassified: {changed} rows changed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
