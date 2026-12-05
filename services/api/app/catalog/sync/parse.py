"""Sitemap locs and Shopify product documents."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from urllib.parse import quote, unquote, urlsplit

from app.catalog.classify import category_for, subcategory_for
from app.catalog.product_text import clean_title, display_title
from app.catalog.sync.chains import ChainSpec
from app.catalog.sync.money import js_agorot, shekel_to_agorot
from app.catalog.sync.types import ParsedProduct, SitemapEntry

_TITLE_LIMIT = 200
_SOURCE_LIMIT = 300
_URL_LIMIT = 500
_HANDLE_LIMIT = 500


def parse_locs(body: bytes) -> list[tuple[str, str | None]]:
    root = ET.fromstring(body)
    found: list[tuple[str, str | None]] = []
    for element in root.iter():
        if _local(element.tag) not in {"url", "sitemap"}:
            continue
        loc: str | None = None
        lastmod: str | None = None
        for child in list(element):
            name = _local(child.tag)
            text = (child.text or "").strip()
            if name == "loc" and text:
                loc = text
            elif name == "lastmod" and text:
                lastmod = text
        if loc:
            found.append((loc, lastmod))
    return found


def entries_from_locs(locs: list[tuple[str, str | None]]) -> list[SitemapEntry]:
    entries: list[SitemapEntry] = []
    for loc, lastmod in locs:
        handle = handle_from_loc(loc)
        if handle:
            entries.append(SitemapEntry(handle=handle, lastmod=parse_lastmod(lastmod)))
    return entries


def handle_from_loc(loc: str) -> str | None:
    path = urlsplit(loc).path
    if "/products/" not in path:
        return None
    segment = unquote(path.rstrip("/").rsplit("/", 1)[-1])
    if not segment or segment.endswith(".xml") or len(segment) > _HANDLE_LIMIT:
        return None
    return segment


def parse_lastmod(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


def parse_products_document(payload: object, spec: ChainSpec) -> list[ParsedProduct]:
    if not isinstance(payload, dict):
        return []
    products = payload.get("products")
    if not isinstance(products, list):
        return []
    parsed: list[ParsedProduct] = []
    for product in products:
        if not isinstance(product, dict):
            continue
        item = product_from_document(product, spec, unit="shekel")
        if item is not None:
            parsed.append(item)
    return parsed


def parse_js_document(payload: object, spec: ChainSpec, handle: str) -> ParsedProduct | None:
    if not isinstance(payload, dict):
        return None
    data = dict(payload)
    data.setdefault("handle", handle)
    return product_from_document(data, spec, unit="agorot")


def product_from_document(
    product: dict[str, object],
    spec: ChainSpec,
    *,
    unit: str,
) -> ParsedProduct | None:
    handle = product.get("handle")
    if not isinstance(handle, str) or not handle.strip():
        return None
    handle = handle.strip()[:_HANDLE_LIMIT]
    external_id = _external_id(product.get("id"))
    title, source_title, _ = derive_titles(product.get("title"))
    variants = _variants(product.get("variants"), unit)
    image = _image(product)
    canonical = _canonical(spec.host, handle)
    if external_id is None or title is None or not variants or image is None or canonical is None:
        return None
    product_type = _product_type(product)
    tags = _tags(product.get("tags"))
    first = variants[0]
    price = first["priceAgorot"]
    compare = first["compareAtAgorot"]
    if not isinstance(price, int):
        return None
    compare_at = compare if isinstance(compare, int) else None
    sku = first["sku"] if isinstance(first["sku"], str) else None
    return ParsedProduct(
        external_id=external_id,
        handle=handle,
        title=title,
        source_title=source_title,
        product_type=product_type,
        tags=tags,
        category=category_for(
            subcategory_for(spec.slug, product_type, title), product_type, tags, title
        ),
        price_agorot=price,
        compare_at_agorot=compare_at,
        canonical_url=canonical,
        image_url=image,
        vendor=_vendor(product.get("vendor")),
        sku=sku,
        variants=variants,
    )


def derive_titles(raw: object) -> tuple[str | None, str | None, str | None]:
    if not isinstance(raw, str):
        return None, None, None
    cleaned = clean_title(raw)
    title = display_title(cleaned)[:_TITLE_LIMIT]
    if not title:
        return None, None, None
    source = cleaned[:_SOURCE_LIMIT]
    source_title = None if source == title else source
    return title, source_title, cleaned


def _product_type(product: dict[str, object]) -> str | None:
    raw = product.get("product_type")
    if not isinstance(raw, str):
        raw = product.get("type")
    if not isinstance(raw, str):
        return None
    text = raw.strip()[:255]
    return text or None


def _tags(value: object) -> list[str]:
    if isinstance(value, str):
        parts = [part.strip() for part in value.split(",")]
    elif isinstance(value, list):
        parts = [item.strip() for item in value if isinstance(item, str)]
    else:
        return []
    return [part[:80] for part in parts if part][:50]


def _variants(value: object, unit: str) -> list[dict[str, object]]:
    if not isinstance(value, list):
        return []
    variants: list[dict[str, object]] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        variant_id = _external_id(item.get("id"))
        price = _price(item.get("price"), unit)
        if variant_id is None or price is None:
            continue
        variants.append(
            {
                "id": variant_id,
                "title": _short_text(item.get("title"), _TITLE_LIMIT),
                "priceAgorot": price,
                "compareAtAgorot": _price(item.get("compare_at_price"), unit),
                "sku": _short_text(item.get("sku"), 80),
            }
        )
    return variants


def _price(value: object, unit: str) -> int | None:
    if unit == "agorot":
        return js_agorot(value)
    return shekel_to_agorot(value)


def _image(product: dict[str, object]) -> str | None:
    images = product.get("images")
    if isinstance(images, list):
        for image in images:
            url = _image_url(image)
            if url:
                return url
    for key in ("image", "featured_image"):
        url = _image_url(product.get(key))
        if url:
            return url
    return None


def _image_url(value: object) -> str | None:
    src = value.get("src") if isinstance(value, dict) else value
    if not isinstance(src, str):
        return None
    text = src.strip()
    if text.startswith("//"):
        text = "https:" + text
    parts = urlsplit(text)
    if parts.scheme.lower() not in {"http", "https"}:
        return None
    if not parts.hostname or not parts.path:
        return None
    url = f"https://{parts.hostname}{parts.path}"
    if len(url) > _URL_LIMIT:
        return None
    return url


def _canonical(host: str, handle: str) -> str | None:
    path = quote(handle, safe="-_")
    url = f"https://{host}/products/{path}"
    if len(url) > _URL_LIMIT:
        return None
    return url


def _short_text(value: object, limit: int) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()[:limit]
    return text or None


def _vendor(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()[:120]
    return text or None


def _external_id(value: object) -> str | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int) and value >= 0:
        text = str(value)
    elif isinstance(value, str) and value.isdigit():
        text = value
    else:
        return None
    if not text or len(text) > 64:
        return None
    return text


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]
