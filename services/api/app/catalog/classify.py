"""Subcategory from stored fields only (D66), so the seed and the full sync agree.

Order: a specific `(chain, product_type)` mapping; else the title's head words
(bigram before unigram), looked up in the department the product type implies
and then in any department; else `other`. Mappings are committed CSVs.
"""

from __future__ import annotations

import csv
import re
from functools import cache
from pathlib import Path

from app.catalog.sync.categories import map_category
from app.catalog.taxonomy import BY_KEY, DEPARTMENTS, OTHER

MAPPINGS = Path(__file__).resolve().parent / "mappings"
AMBIGUOUS = "ambiguous"
ANY_SCOPE = "*"

_COUNT_WORDS = frozenset(
    {"זוג", "זוגות", "מארז", "שלישיית", "שלישייה", "רביעיית", "ערכת", "ערכה", "יחידות"}
)
_TOKEN = re.compile(r"[0-9A-Za-z\u0590-\u05FF\"'׳״]+")
_QUOTES = "\"'׳״"


def tokens(title: str) -> list[str]:
    found = (token.strip(_QUOTES).lower() for token in _TOKEN.findall(title or ""))
    return [token for token in found if token]


def head_words(title: str) -> tuple[str | None, str | None]:
    """First meaningful word, and it with the next word."""
    words = [token for token in tokens(title) if not token.isdigit()]
    while words and words[0] in _COUNT_WORDS:
        words.pop(0)
    if not words:
        return None, None
    return words[0], (f"{words[0]} {words[1]}" if len(words) > 1 else None)


def type_value(chain: str, product_type: str | None) -> str | None:
    return _type_map().get((chain, (product_type or "").strip()))


def scope_for(value: str | None) -> str:
    if value and value.startswith("dept:"):
        return value[5:]
    if value in BY_KEY:
        return BY_KEY[value].department
    return ANY_SCOPE


def subcategory_for(chain: str, product_type: str | None, title: str) -> str:
    value = type_value(chain, product_type)
    if value in BY_KEY:
        return value
    scope = scope_for(value)
    unigram, bigram = head_words(title)
    heads = _head_map()
    for words in (bigram, unigram):
        if not words:
            continue
        for where in (scope, ANY_SCOPE):
            found = heads.get((where, words))
            if found in BY_KEY:
                return found
    return OTHER


def category_for(
    subcategory: str, product_type: str | None, tags: list[str] | None, title: str
) -> str:
    if subcategory in BY_KEY:
        return BY_KEY[subcategory].category
    return map_category(product_type or "", tags or [], title)


def _read(name: str) -> list[dict[str, str]]:
    path = MAPPINGS / name
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


@cache
def _type_map() -> dict[tuple[str, str], str]:
    return {
        (row["chain"], row["product_type"].strip()): row["subcategory"].strip()
        for row in _read("product_types.csv")
    }


@cache
def _head_map() -> dict[tuple[str, str], str]:
    heads = {
        (row["scope"], row["words"].strip()): row["subcategory"].strip()
        for row in _read("head_words.csv")
    }
    # An untyped product may use a department's head words when every department agrees.
    agreed: dict[str, set[str]] = {}
    for (scope, words), value in heads.items():
        if scope != ANY_SCOPE:
            agreed.setdefault(words, set()).add(value)
    for words, values in agreed.items():
        if len(values) == 1:
            heads.setdefault((ANY_SCOPE, words), next(iter(values)))
    return heads


def valid_value(value: str, *, allow_department: bool) -> bool:
    if value in BY_KEY or value == AMBIGUOUS:
        return True
    return allow_department and value.startswith("dept:") and value[5:] in DEPARTMENTS
