"""Map a Shopify product onto a registry category, or `other`."""

from __future__ import annotations

from app.catalog.product_text import classify


def map_category(product_type: str, tags: list[str], title: str) -> str:
    mapped = classify(product_type, "", tags)
    if mapped:
        return mapped
    mapped = classify("", title, [])
    if mapped:
        return mapped
    return "other"
