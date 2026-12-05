"""Tooling for the committed classification CSVs: export inputs, report coverage.

python -m app.catalog.sync.mapping export-types
python -m app.catalog.sync.mapping export-heads
python -m app.catalog.sync.mapping report
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from sqlalchemy import select

from app.catalog.classify import (
    AMBIGUOUS,
    _head_map,
    _type_map,
    head_words,
    scope_for,
    subcategory_for,
    type_value,
)
from app.catalog.models import CatalogItem, Chain
from app.catalog.taxonomy import BY_KEY, OTHER
from app.db import SessionFactory

WORK = Path("/srv/.mapping-work")


def _products(session) -> list[tuple[str, str, str, str]]:
    rows = session.execute(
        select(Chain.slug, CatalogItem.product_type, CatalogItem.title, CatalogItem.category)
        .join(Chain, Chain.id == CatalogItem.chain_id)
        .where(CatalogItem.removed_at.is_(None))
    )
    return [(slug, (ptype or "").strip(), title, category) for slug, ptype, title, category in rows]


def _samples(titles: list[str], n: int = 3) -> list[str]:
    ordered = sorted(set(titles))
    if len(ordered) <= n:
        return ordered
    step = (len(ordered) - 1) / (n - 1)
    return [ordered[round(i * step)] for i in range(n)]


def export_types(products) -> None:
    groups: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    for chain, ptype, title, category in products:
        groups[(chain, ptype)].append((title, category))
    by_chain: dict[str, list[dict]] = defaultdict(list)
    for (chain, ptype), items in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        by_chain[chain].append(
            {
                "chain": chain,
                "product_type": ptype,
                "count": len(items),
                "legacy_category": Counter(c for _, c in items).most_common(1)[0][0],
                "samples": _samples([t for t, _ in items], 5),
            }
        )
    for chain, rows in by_chain.items():
        _write(f"types-{chain}.jsonl", rows)
        print(chain, len(rows), "types", sum(r["count"] for r in rows), "products")


def export_heads(products, min_count: int = 3) -> None:
    """Head words of products the type map does not settle, grouped by scope."""
    unigrams: dict[tuple[str, str], list[str]] = defaultdict(list)
    bigrams: dict[tuple[str, str], list[str]] = defaultdict(list)
    for chain, ptype, title, _ in products:
        value = type_value(chain, ptype)
        if value in BY_KEY:
            continue
        scope = scope_for(value)
        unigram, bigram = head_words(title)
        if unigram:
            unigrams[(scope, unigram)].append(title)
        if bigram:
            bigrams[(scope, bigram)].append(title)
    rows = []
    for (scope, word), titles in unigrams.items():
        if len(titles) < min_count:
            continue
        rows.append(_head_row(scope, word, titles))
        # Bigrams only where the head word alone is common enough to be mixed.
        if len(titles) >= 8:
            for (bscope, bigram), btitles in bigrams.items():
                same_head = bscope == scope and bigram.split(" ", 1)[0] == word
                if same_head and len(btitles) >= min_count:
                    rows.append(_head_row(scope, bigram, btitles))
    rows.sort(key=lambda r: (r["scope"], -r["count"]))
    by_scope: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_scope[row["scope"]].append(row)
    for scope, scoped in by_scope.items():
        name = "any" if scope == "*" else scope
        _write(f"heads-{name}.jsonl", scoped)
        print(scope, len(scoped), "rows", sum(r["count"] for r in scoped if " " not in r["words"]))


def _head_row(scope: str, words: str, titles: list[str]) -> dict:
    return {"scope": scope, "words": words, "count": len(titles), "samples": _samples(titles, 4)}


def report(products) -> None:
    counts: Counter[str] = Counter()
    disagree: Counter[tuple[str, str]] = Counter()
    for chain, ptype, title, category in products:
        sub = subcategory_for(chain, ptype, title)
        counts[sub] += 1
        if sub != OTHER and category != "other" and BY_KEY[sub].category != category:
            disagree[(sub, category)] += 1
    total = sum(counts.values())
    print(f"products {total}, other {counts[OTHER]} ({counts[OTHER] / total:.1%})")
    print(f"type rows {len(_type_map())}, head rows {len(_head_map())}")
    for key in BY_KEY:
        flag = "" if 5 <= counts[key] <= 800 else "  <-- outside 5..800"
        print(f"  {key:24} {counts[key]:6}{flag}")
    print("legacy category disagreements (subcategory, old category):")
    for (sub, category), n in disagree.most_common(25):
        print(f"  {sub:24} {category:10} {n}")
    ambiguous = sum(1 for v in _type_map().values() if v == AMBIGUOUS)
    print(f"ambiguous type rows {ambiguous}")


def _write(name: str, rows: list[dict]) -> None:
    WORK.mkdir(exist_ok=True)
    with (WORK / name).open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main(argv: list[str]) -> int:
    command = argv[1] if len(argv) > 1 else "report"
    with SessionFactory() as session:
        products = _products(session)
    {"export-types": export_types, "export-heads": export_heads, "report": report}[command](
        products
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
