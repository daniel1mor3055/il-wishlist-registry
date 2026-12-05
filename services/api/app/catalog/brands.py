"""One brand key per vendor, so `מיננה - Minene`, `מיננה | minene` and `Minene` are one brand.

The key is the Latin part, lowercased, when the vendor has one; otherwise the
trimmed, lowercased vendor, then `ALIASES`. `brand_key` and `brand_key_sql` must
stay the same rule.
"""

from __future__ import annotations

import re

from sqlalchemy import case, func
from sqlalchemy.sql.elements import ColumnElement

#: Hebrew-only vendor strings that are a brand other rows spell in Latin.
ALIASES = {
    "מאמ": "mam",
    "טל רהיטי תינוקות": "tal",
    "מליסה ודאג": "melissa&doug",
    "הוט ווילס": "hot wheels",
    "ליפ פרוג": "leapfrog",
}

_LATIN = re.compile(r"[a-z]")
_NOT_LATIN_WORD = re.compile(r"[^a-z0-9&]+")
_AMPERSAND = re.compile(r"\s*&\s*")
_SPACES = re.compile(r"\s+")


def brand_key(raw: str) -> str:
    lowered = raw.lower()
    if _LATIN.search(lowered):
        latin = _NOT_LATIN_WORD.sub(" ", lowered)
        return _AMPERSAND.sub("&", latin).strip(" &")
    plain = _SPACES.sub(" ", raw.strip()).lower()
    return ALIASES.get(plain, plain)


def brand_key_sql(column: ColumnElement[str]) -> ColumnElement[str]:
    lowered = func.lower(column)
    latin = func.regexp_replace(lowered, "[^a-z0-9&]+", " ", "g")
    latin = func.btrim(func.regexp_replace(latin, r"\s*&\s*", "&", "g"), " &")
    plain = func.lower(func.trim(func.regexp_replace(column, r"\s+", " ", "g")))
    aliased = case(ALIASES, value=plain, else_=plain)
    return case((lowered.op("~")("[a-z]"), latin), else_=aliased)
