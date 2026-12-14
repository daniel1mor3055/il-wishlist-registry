"""How a typed Hebrew word becomes a pattern, and which needs a query names.

Per word: one leading ו/ה/ב/ל/מ/ש/כ is optional when 4+ letters remain, a final
ה or ת matches either (construct form), a final letter matches its medial form,
and a light plural (ים/ות) matches the singular. Gear brands match across scripts
and through common misspellings. A shopper's synonym folds onto the term titles use.
Patterns stay regexes the trigram GIN index can serve.
"""

from __future__ import annotations

import re
from collections import defaultdict

from app.catalog.taxonomy import SUBCATEGORIES

_PREFIXES = "והבלמשכ"
_TO_MEDIAL = {"ץ": "צ", "ך": "כ", "ם": "מ", "ן": "נ", "ף": "פ"}
_TO_FINAL = {medial: final for final, medial in _TO_MEDIAL.items()}
_HEBREW = re.compile(r"[\u05d0-\u05ea]")

#: Hebrew spelling → Latin brand word, for brands shoppers type either way.
TRANSLITERATIONS = {
    "סייבקס": "cybex",
    "בוגבו": "bugaboo",
    "סטוקי": "stokke",
    "סטוקה": "stokke",
    "צ'יקו": "chicco",
    "ציקו": "chicco",
    "בריטקס": "britax",
    "מקסי": "maxi",
    "קוזי": "cosi",
    "ג'ואי": "joie",
    "נונה": "nuna",
    "אינגלזינה": "inglesina",
    "פרגו": "perego",
    "יויו": "yoyo",
    "בייביזן": "babyzen",
    "אנקס": "anex",
    "דונה": "doona",
    "אוונט": "avent",
    "טומי": "tommee",
    "טיפי": "tippee",
    "מדלה": "medela",
    "ביורן": "bjorn",
    "בייביביורן": "babybjorn",
    "ארגובייבי": "ergobaby",
    "נובי": "nuby",
    "מיננה": "minene",
    "טוויגי": "twigy",
    "גרקו": "graco",
    "מאנצ'קין": "munchkin",
    "קינדרקראפט": "kinderkraft",
    "האוק": "hauck",
    "מושי": "mushie",
    "ברזה": "brezza",
    "בריזה": "brezza",
}
#: Latin misspellings of a brand word, also replaced inside a word (`babybreeze`).
MISSPELLINGS = {
    "breeze": "brezza",
    "breza": "brezza",
}
#: Shopper stem → the term shop titles use. Plural and a leading ה fold first.
SYNONYMS = {
    "מעקר": "סטריליזטור",
}
_LATIN_TO_HEBREW: dict[str, list[str]] = defaultdict(list)
for _hebrew, _latin in TRANSLITERATIONS.items():
    _LATIN_TO_HEBREW[_latin].append(_hebrew)


def normalize(word: str) -> str:
    """The comparable stem: no final letters, plural or trailing ה/ת."""
    word = word.lower()
    if len(word) >= 5 and word[-2:] in ("ים", "ות"):
        word = word[:-2]
    elif len(word) >= 3 and word[-1] in "הת":
        word = word[:-1]
    return word.translate(str.maketrans(_TO_MEDIAL))


def _surface_stems(word: str) -> set[str]:
    found = {normalize(word)}
    if _HEBREW.match(word) and word[0] in _PREFIXES and len(word) > 4:
        found.add(normalize(word[1:]))
    return found


def _synonym_targets(word: str) -> list[str]:
    found: list[str] = []
    for stem in _surface_stems(word):
        target = SYNONYMS.get(stem)
        if target and target not in found:
            found.append(target)
    return found


def stems(word: str) -> set[str]:
    found = _surface_stems(word)
    for target in _synonym_targets(word):
        found.update(_surface_stems(target))
    return found


def word_body(word: str) -> str:
    """The word without the boundary, for anchored matches such as the head noun."""
    word = word.lower()
    if not _HEBREW.search(word):
        return re.escape(word)
    if len(word) >= 5 and word[-2:] in ("ים", "ות"):
        return _loose_tail(word[:-2])
    last = word[-1]
    if last in _TO_MEDIAL:
        return f"{re.escape(word[:-1])}[{last}{_TO_MEDIAL[last]}]"
    if last in "הת" and len(word) >= 3:
        return f"{re.escape(word[:-1])}[הת]"
    return _loose_tail(word)


def word_pattern(word: str) -> str:
    word = word.lower()
    alternatives = [_hebrew_pattern(word) if _HEBREW.search(word) else re.escape(word)]
    if word in TRANSLITERATIONS:
        alternatives.append(re.escape(TRANSLITERATIONS[word]))
    latin = [word]
    for wrong, right in MISSPELLINGS.items():
        if wrong in word:
            latin.append(word.replace(wrong, right))
            alternatives.append(re.escape(latin[-1]))
    for spelling in latin:
        for hebrew in _LATIN_TO_HEBREW.get(spelling, ()):
            alternatives.append(_hebrew_pattern(hebrew))
    for target in _synonym_targets(word):
        pattern = _hebrew_pattern(target) if _HEBREW.search(target) else re.escape(target)
        alternatives.append(pattern)
    if len(alternatives) == 1:
        return alternatives[0]
    return "(" + "|".join(alternatives) + ")"


def _hebrew_pattern(word: str) -> str:
    body = word_body(word[1:]) if word[0] in _PREFIXES and len(word) > 4 else word_body(word)
    return f"(^|[^\u05d0-\u05ea])[{_PREFIXES}]{{0,2}}{body}"


def _loose_tail(stem: str) -> str:
    last = stem[-1]
    if last in _TO_FINAL:
        return f"{re.escape(stem[:-1])}[{last}{_TO_FINAL[last]}]"
    return re.escape(stem)


def term_hits(words: list[str]) -> dict[int, set[str]]:
    """Query word index → subcategories one of whose terms the query spells out."""
    word_stems = [stems(word) for word in words]
    hits: dict[int, set[str]] = defaultdict(set)
    for sub in SUBCATEGORIES:
        for term in sub.terms:
            positions = []
            for part in term.split():
                target = normalize(part)
                index = next((i for i, s in enumerate(word_stems) if target in s), None)
                if index is None:
                    break
                positions.append(index)
            else:
                for index in positions:
                    hits[index].add(sub.key)
    return hits


def named_subcategory(words: list[str]) -> str | None:
    """The need the query names: the term covering most query words, taxonomy order."""
    best: tuple[int, str] | None = None
    word_stems = [stems(word) for word in words]
    for sub in SUBCATEGORIES:
        for term in sub.terms:
            parts = [normalize(part) for part in term.split()]
            covered = all(any(part in s for s in word_stems) for part in parts)
            if covered and (best is None or len(parts) > best[0]):
                best = (len(parts), sub.key)
    return best[1] if best else None
