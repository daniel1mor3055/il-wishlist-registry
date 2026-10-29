"""Decimal shekel strings to agorot. Floats are rejected."""

from __future__ import annotations


def shekel_to_agorot(value: object) -> int | None:
    if isinstance(value, bool) or isinstance(value, float) or value is None:
        return None
    if isinstance(value, int):
        if value <= 0:
            return None
        return value * 100
    if isinstance(value, str):
        return _decimal_shekels(value.strip())
    return None


def js_agorot(value: object) -> int | None:
    if isinstance(value, bool) or isinstance(value, float) or value is None:
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, str):
        text = value.strip()
        if text.isdigit():
            number = int(text)
            return number if number > 0 else None
    return None


def _decimal_shekels(text: str) -> int | None:
    if not text or text[0] in "+-":
        return None
    if text.count(".") > 1:
        return None
    whole, dot, frac = text.partition(".")
    if dot and not frac:
        return None
    if not whole:
        whole = "0"
    if not whole.isdigit() or (frac and not frac.isdigit()):
        return None
    agorot = int(whole) * 100
    if frac:
        if len(frac) <= 2:
            agorot += int(frac.ljust(2, "0"))
        else:
            agorot += int(frac[:2])
            if int(frac[2]) >= 5:
                agorot += 1
    return agorot if agorot > 0 else None
