"""Catalog search.

Every typed word must match (title, source title, brand, or a need term naming the
product's subcategory); `search_terms` owns the Hebrew forms. A colour family is one
result: its best-ranked row stands for it and the others ride along, so totals and
facet counts count families.

The default order puts the searched thing first: titles that start with the first
word, then other matches, then accessories for it (`כיסוי לעגלה`, `עגלה לבובה`).
Inside a tier, the stored `rank_score` (D66), then nearness to the median price.
The first screens apply diversity caps per brand, model line and store. Price sorts
tie-break on id. Each facet counts the current query with every other filter
applied and its own dimension left off.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass, replace

from sqlalchemy import (
    String,
    case,
    cast,
    func,
    literal,
    literal_column,
    or_,
    select,
    tuple_,
)
from sqlalchemy.orm import Session

from app.catalog.brands import brand_key, brand_key_sql
from app.catalog.models import CatalogItem, Chain
from app.catalog.schemas import (
    CatalogChainFacet,
    CatalogFacets,
    CatalogFamilyMember,
    CatalogPage,
    CatalogPriceBand,
    CatalogResult,
    CatalogSort,
    CatalogValueFacet,
)
from app.catalog.search_terms import named_subcategory, term_hits, word_body, word_pattern
from app.catalog.taxonomy import BY_KEY

MAX_LIMIT = 48
VENDOR_CAP = 40
FAMILY_CAP = 24

_COUNT_WORDS = "זוג|מארז|סט|שלישיית|ערכת|ערכה"
#: A word this long may be a two-word brand typed as one (`babybrezza`).
_JOINED_VENDOR_MIN = 8
#: Positions that get diversity caps, and how far ahead a cap may reach.
_DIVERSE_HEAD = 48
_LOOKAHEAD = 36
_WINDOW = 12
_CAPS = {"brand": 2, "model": 1, "chain": 3}


@dataclass(frozen=True)
class _Filters:
    words: tuple[str, ...] = ()
    category: str | None = None
    subcategory: str | None = None
    facet: str | None = None
    chains: tuple[str, ...] = ()
    vendors: tuple[str, ...] = ()
    price_min: int | None = None
    price_max: int | None = None
    on_sale: bool = False
    #: Price thirds of the subcategory: [low, high) in agorot, either end open.
    band: tuple[int | None, int | None] | None = None


def search_catalog(
    session: Session,
    *,
    query: str | None = None,
    category: str | None = None,
    subcategory: str | None = None,
    facet: str | None = None,
    chains: list[str] | None = None,
    vendors: list[str] | None = None,
    price_min: int | None = None,
    price_max: int | None = None,
    on_sale: bool = False,
    band: str | None = None,
    sort: CatalogSort = "relevance",
    offset: int = 0,
    limit: int = 24,
) -> CatalogPage:
    limit = max(1, min(limit, MAX_LIMIT))
    offset = max(0, offset)
    filters = _Filters(
        words=tuple((query or "").split()),
        category=category,
        subcategory=subcategory,
        facet=facet.strip() if facet and facet.strip() else None,
        chains=tuple(chains or ()),
        vendors=tuple(vendors or ()),
        price_min=price_min,
        price_max=price_max,
        on_sale=on_sale,
    )
    cuts = _band_cuts(session, filters) if subcategory else None
    if band and cuts:
        filters = replace(filters, band=_band_range(band, cuts))
    conds = _conditions(filters)
    if sort == "relevance":
        ids = _recommended_ids(session, conds, filters.words, offset=offset, limit=limit)
    else:
        reps = _representatives(conds, filters.words)
        price = reps.c.price
        ids = list(
            session.scalars(
                select(reps.c.id)
                .order_by(price.desc() if sort == "price_desc" else price, reps.c.id)
                .offset(offset)
                .limit(limit)
            )
        )

    return CatalogPage(
        results=_results(session, ids, conds),
        total=session.scalar(_joined(func.count(func.distinct(_family()))).where(*conds)) or 0,
        facets=_facets(session, filters, cuts),
        subcategory_hint=_hint(session, filters),
    )


@dataclass(frozen=True)
class NeedStats:
    total: int
    thumbnails: tuple[str, ...]


def need_stats(
    session: Session, *, thumbnails: int = 3, chains: Sequence[str] = ()
) -> dict[str, NeedStats]:
    """Products per subcategory (families), and the images of its top picks."""
    live = [CatalogItem.removed_at.is_(None), CatalogItem.subcategory.is_not(None)]
    if chains:
        live.append(Chain.slug.in_(list(chains)))
    totals = dict(
        session.execute(
            _joined(CatalogItem.subcategory, _families())
            .where(*live)
            .group_by(CatalogItem.subcategory)
        ).all()
    )
    family = _family()
    reps = (
        select(
            CatalogItem.subcategory.label("sub"),
            CatalogItem.image_url.label("image"),
            CatalogItem.rank_score.label("score"),
            CatalogItem.id.label("id"),
            Chain.slug.label("chain"),
            func.coalesce(CatalogItem.brand_key, CatalogItem.vendor).label("brand"),
            CatalogItem.model_key.label("model"),
            func.row_number()
            .over(
                partition_by=family,
                order_by=(
                    CatalogItem.rank_score.desc().nulls_last(),
                    CatalogItem.price_agorot,
                    CatalogItem.id,
                ),
            )
            .label("pick"),
        )
        .select_from(CatalogItem)
        .join(Chain, Chain.id == CatalogItem.chain_id)
        .where(*live)
        .subquery()
    )
    place = func.row_number().over(
        partition_by=reps.c.sub, order_by=(reps.c.score.desc().nulls_last(), reps.c.id)
    )
    top = (
        select(reps, place.label("place"))
        .where(reps.c.pick == 1, reps.c.image.is_not(None))
        .subquery()
    )
    by_sub: dict[str, list] = {}
    for row in session.execute(
        select(top, literal(0).label("tier"))
        .where(top.c.place <= 12)
        .order_by(top.c.sub, top.c.place)
    ):
        by_sub.setdefault(row.sub, []).append(row)
    return {
        sub: NeedStats(
            total=total,
            thumbnails=tuple(
                row.image for row in diversify(by_sub.get(sub, []), positions=thumbnails)
            )[:thumbnails],
        )
        for sub, total in totals.items()
    }


def chain_totals(session: Session) -> list[CatalogChainFacet]:
    """Every chain with its live families, for the needs home's store chips."""
    rows = session.execute(
        select(Chain.slug, Chain.name_he, func.count(func.distinct(_family())))
        .select_from(Chain)
        .outerjoin(
            CatalogItem,
            (CatalogItem.chain_id == Chain.id) & CatalogItem.removed_at.is_(None),
        )
        .group_by(Chain.slug, Chain.name_he)
    ).all()
    return [CatalogChainFacet(slug=slug, name_he=name, count=count) for slug, name, count in rows]


def subcategories_of(session: Session, products: set[tuple[str, str]]) -> set[str]:
    """Subcategories of the given (chain slug, external id) pairs that the catalog knows."""
    if not products:
        return set()
    rows = session.scalars(
        _joined(CatalogItem.subcategory).where(
            CatalogItem.subcategory.is_not(None),
            tuple_(Chain.slug, CatalogItem.external_id).in_(sorted(products)),
        )
    )
    return set(rows)


def catalog_category(session: Session, chain_slug: str, external_id: str) -> str | None:
    """The derived category of a synced product, so a paste lands where search puts it (D61)."""
    return session.scalar(
        _joined(CatalogItem.category).where(
            Chain.slug == chain_slug, CatalogItem.external_id == external_id
        )
    )


def _family():
    return func.coalesce(CatalogItem.family_key, cast(CatalogItem.id, String))


def _joined(*columns: object):
    return select(*columns).select_from(CatalogItem).join(Chain, Chain.id == CatalogItem.chain_id)


def _conditions(filters: _Filters, skip: str | None = None) -> list:
    conds: list = [CatalogItem.removed_at.is_(None)]
    hits = term_hits(list(filters.words))
    for index, word in enumerate(filters.words):
        pattern = word_pattern(word)
        matches = [
            CatalogItem.title.op("~*")(pattern),
            CatalogItem.source_title.op("~*")(pattern),
            CatalogItem.vendor.op("~*")(pattern),
        ]
        if len(word) >= _JOINED_VENDOR_MIN:
            joined = func.regexp_replace(CatalogItem.vendor, r"\s+", "", "g")
            matches.append(joined.op("~*")(pattern))
        if hits.get(index):
            matches.append(CatalogItem.subcategory.in_(sorted(hits[index])))
        conds.append(or_(*matches))
    if filters.category and skip != "category":
        conds.append(CatalogItem.category == filters.category)
    if filters.subcategory and skip != "subcategory":
        conds.append(CatalogItem.subcategory == filters.subcategory)
    if filters.facet and skip != "facet":
        conds.append(_facet_match(filters.facet))
    if filters.chains and skip != "chain":
        conds.append(Chain.slug.in_(filters.chains))
    if filters.vendors and skip != "vendor":
        keys = {brand_key(v) for v in filters.vendors}
        conds.append(brand_key_sql(CatalogItem.vendor).in_(keys))
    if skip != "price":
        if filters.price_min is not None:
            conds.append(CatalogItem.price_agorot >= filters.price_min)
        if filters.price_max is not None:
            conds.append(CatalogItem.price_agorot <= filters.price_max)
        if filters.band is not None:
            low, high = filters.band
            if low is not None:
                conds.append(CatalogItem.price_agorot >= low)
            if high is not None:
                conds.append(CatalogItem.price_agorot < high)
    if filters.on_sale:
        conds.append(CatalogItem.compare_at_agorot > CatalogItem.price_agorot)
    return conds


def _facet_match(facet: str):
    pattern = r"\s+".join(word_body(word) for word in facet.split())
    return or_(CatalogItem.title.op("~*")(pattern), CatalogItem.source_title.op("~*")(pattern))


def _tier(words: tuple[str, ...]):
    if not words:
        return literal(0)
    first = word_body(words[0])
    head = CatalogItem.title.op("~*")(f"^(({_COUNT_WORDS})\\s+)?{first}")
    accessory = f"(^|\\s)ל{first}"
    if not words[0].startswith("בוב"):
        accessory += "|(^|\\s)לבוב"
    return case((CatalogItem.title.op("~*")(accessory), 2), (head, 0), else_=1)


def _representatives(conds: list, words: tuple[str, ...]):
    """One row per family: the best-ranked, then cheapest."""
    family = _family()
    term = " ".join(words)
    similarity = (
        func.greatest(
            func.similarity(CatalogItem.title, term),
            func.similarity(func.coalesce(CatalogItem.source_title, ""), term),
        )
        if words
        else literal(0.0)
    )
    pick = func.row_number().over(
        partition_by=family,
        order_by=(
            CatalogItem.rank_score.desc().nulls_last(),
            CatalogItem.price_agorot,
            CatalogItem.id,
        ),
    )
    every = (
        _joined(
            CatalogItem.id,
            CatalogItem.price_agorot.label("price"),
            CatalogItem.rank_score.label("score"),
            Chain.slug.label("chain"),
            func.coalesce(CatalogItem.brand_key, CatalogItem.vendor).label("brand"),
            CatalogItem.model_key.label("model"),
            _tier(words).label("tier"),
            similarity.label("sim"),
            pick.label("pick"),
        )
        .where(*conds)
        .subquery()
    )
    return select(every).where(every.c.pick == 1).cte("reps")


def _recommended_ids(
    session: Session, conds: list, words: tuple[str, ...], *, offset: int, limit: int
) -> list:
    reps = _representatives(conds, words)
    core = (
        select(func.percentile_cont(0.5).within_group(reps.c.price))
        .where(reps.c.tier < 2)
        .scalar_subquery()
    )
    every = select(func.percentile_cont(0.5).within_group(reps.c.price)).scalar_subquery()
    ordered = select(reps.c.id, reps.c.tier, reps.c.chain, reps.c.brand, reps.c.model).order_by(
        reps.c.tier,
        reps.c.score.desc().nulls_last(),
        func.abs(reps.c.price - func.coalesce(core, every)),
        reps.c.sim.desc(),
        reps.c.id,
    )
    head_size = _DIVERSE_HEAD + _LOOKAHEAD
    head = session.execute(ordered.limit(head_size)).all()
    arranged = [row.id for row in diversify(head, positions=_DIVERSE_HEAD)]
    page = arranged[offset : offset + limit]
    if len(head) == head_size and offset + limit > head_size:
        start = max(offset, head_size)
        rest = session.execute(ordered.offset(start).limit(offset + limit - start)).all()
        page += [row.id for row in rest]
    return page


def diversify(rows: list, *, positions: int) -> list:
    """Reorder the first `positions` so no window of 12 exceeds the caps.

    Looks ahead within the same tier only; when nothing fits, takes the next row.
    Rows need `tier`, `chain`, `brand` and `model` attributes.
    """
    pending = deque(rows)
    placed: list = []
    while pending and len(placed) < positions:
        recent = placed[-(_WINDOW - 1) :]
        choice = 0
        for index, row in enumerate(list(pending)[:_LOOKAHEAD]):
            if row.tier != pending[0].tier:
                break
            if _fits(row, recent):
                choice = index
                break
        placed.append(pending[choice])
        del pending[choice]
    return placed + list(pending)


def _fits(row, recent: list) -> bool:
    for field, cap in _CAPS.items():
        value = getattr(row, field)
        if value and sum(1 for other in recent if getattr(other, field) == value) >= cap:
            return False
    return True


def _results(session: Session, ids: list, conds: list) -> list[CatalogResult]:
    if not ids:
        return []
    rows = {
        item.id: (item, slug, name)
        for item, slug, name in session.execute(
            select(CatalogItem, Chain.slug, Chain.name_he)
            .join(Chain, Chain.id == CatalogItem.chain_id)
            .where(CatalogItem.id.in_(ids))
        )
    }
    keys = {item.family_key for item, _, _ in rows.values() if item.family_key}
    members: dict[str, list[CatalogItem]] = {}
    if keys:
        for member in session.scalars(
            _joined(CatalogItem)
            .where(*conds, CatalogItem.family_key.in_(keys))
            .order_by(CatalogItem.price_agorot, CatalogItem.title, CatalogItem.id)
        ):
            members.setdefault(member.family_key, []).append(member)
    results = []
    for item_id in ids:
        item, slug, name = rows[item_id]
        family = members.get(item.family_key, []) if item.family_key else []
        results.append(
            CatalogResult(
                id=item.id,
                external_id=item.external_id,
                title=item.title,
                source_title=item.source_title,
                category=item.category,
                price_agorot=item.price_agorot,
                compare_at_agorot=item.compare_at_agorot,
                image_url=item.image_url,
                canonical_url=item.canonical_url,
                chain_slug=slug,
                chain_name_he=name,
                vendor=item.vendor,
                subcategory=item.subcategory,
                family=[_member(m) for m in family[:FAMILY_CAP]] if len(family) > 1 else [],
            )
        )
    return results


def _member(item: CatalogItem) -> CatalogFamilyMember:
    return CatalogFamilyMember(
        id=item.id,
        external_id=item.external_id,
        title=item.title,
        source_title=item.source_title,
        price_agorot=item.price_agorot,
        image_url=item.image_url,
        canonical_url=item.canonical_url,
    )


def _facets(session: Session, filters: _Filters, cuts: tuple[int, int] | None) -> CatalogFacets:
    return CatalogFacets(
        chains=_chain_facet(session, _conditions(filters, "chain"), list(filters.chains)),
        categories=_value_facet(session, _conditions(filters, "category"), CatalogItem.category),
        vendors=_vendor_facet(session, _conditions(filters, "vendor"), list(filters.vendors)),
        subcategories=_value_facet(
            session,
            [*_conditions(filters, "subcategory"), CatalogItem.subcategory.is_not(None)],
            CatalogItem.subcategory,
        ),
        title_facets=_title_facets(session, filters),
        price_bands=_price_bands(session, filters, cuts),
    )


def _families():
    return func.count(func.distinct(_family()))


def _chain_facet(session: Session, conds: list, selected: list[str]) -> list[CatalogChainFacet]:
    rows = session.execute(
        _joined(Chain.slug, Chain.name_he, _families())
        .where(*conds)
        .group_by(Chain.slug, Chain.name_he)
        .order_by(_families().desc(), Chain.slug)
    ).all()
    ordered = [(slug, name, count) for slug, name, count in rows]
    present = {slug for slug, _, _ in ordered}
    missing = [slug for slug in selected if slug not in present]
    if missing:
        names = {
            slug: name
            for slug, name in session.execute(
                select(Chain.slug, Chain.name_he).where(Chain.slug.in_(missing))
            ).all()
        }
        for slug in missing:
            if slug in names:
                ordered.append((slug, names[slug], 0))
    return [
        CatalogChainFacet(slug=slug, name_he=name, count=count) for slug, name, count in ordered
    ]


def _value_facet(session: Session, conds: list, column) -> list[CatalogValueFacet]:
    rows = session.execute(
        _joined(column, _families())
        .where(*conds)
        .group_by(column)
        .order_by(_families().desc(), column)
    ).all()
    return [CatalogValueFacet(value=value, count=count) for value, count in rows]


def _vendor_facet(session: Session, conds: list, selected: list[str]) -> list[CatalogValueFacet]:
    key = brand_key_sql(CatalogItem.vendor)
    # Bound regex params differ per occurrence, so GROUP BY names the output column.
    brand = literal_column("brand")
    counted = _families()
    grouped = (
        _joined(
            key.label("brand"),
            func.mode().within_group(func.trim(CatalogItem.vendor)).label("label"),
            counted.label("n"),
        )
        .where(*conds)
        .where(func.length(func.trim(CatalogItem.vendor)) > 0)
        .group_by(brand)
    )
    top = session.execute(
        grouped.order_by(literal_column("n").desc(), brand).limit(VENDOR_CAP)
    ).all()
    found = {value for value, _label, _count in top}
    wanted: dict[str, str] = {}
    for raw in selected:
        text = raw.strip()
        if text:
            wanted.setdefault(brand_key(text), text)
    missing = {value: raw for value, raw in wanted.items() if value not in found}
    extras: list[tuple[str, str, int]] = []
    if missing:
        rows = {
            value: (label, count)
            for value, label, count in session.execute(grouped.where(key.in_(missing))).all()
        }
        for value, raw in missing.items():
            label, count = rows.get(value, (raw, 0))
            extras.append((value, label, count))
    return [
        CatalogValueFacet(value=value, label=label, count=count)
        for value, label, count in [*top, *extras]
    ]


def _title_facets(session: Session, filters: _Filters) -> list[CatalogValueFacet]:
    sub = BY_KEY.get(filters.subcategory or "")
    if sub is None or not sub.facets:
        return []
    conds = _conditions(filters, "facet")
    facets = []
    for facet in sub.facets:
        count = session.scalar(_joined(_families()).where(*conds, _facet_match(facet))) or 0
        if count or facet == filters.facet:
            facets.append(CatalogValueFacet(value=facet, count=count))
    return facets


_BANDS = ("low", "mid", "high")


def _band_cuts(session: Session, filters: _Filters) -> tuple[int, int] | None:
    """Thirds of the subcategory's prices, so "חסכוני" means cheap for this need."""
    reps = _representatives(_conditions(filters, "price"), ())
    low, high = session.execute(
        select(
            func.percentile_cont(1 / 3).within_group(reps.c.price),
            func.percentile_cont(2 / 3).within_group(reps.c.price),
        )
    ).one()
    if low is None or high is None:
        return None
    low_cut, high_cut = _whole_shekels(low), _whole_shekels(high)
    return None if high_cut <= low_cut else (low_cut, high_cut)


def _band_range(band: str, cuts: tuple[int, int]) -> tuple[int | None, int | None] | None:
    low, high = cuts
    return {"low": (None, low), "mid": (low, high), "high": (high, None)}.get(band)


def _price_bands(
    session: Session, filters: _Filters, cuts: tuple[int, int] | None
) -> list[CatalogPriceBand]:
    if cuts is None:
        return []
    reps = _representatives(_conditions(replace(filters, band=None), "price"), ())
    bands = []
    for value in _BANDS:
        low, high = _band_range(value, cuts) or (None, None)
        where = []
        if low is not None:
            where.append(reps.c.price >= low)
        if high is not None:
            where.append(reps.c.price < high)
        count = session.scalar(select(func.count()).select_from(reps).where(*where)) or 0
        bands.append(CatalogPriceBand(value=value, min_agorot=low, max_agorot=high, count=count))
    return bands


def _whole_shekels(agorot: float) -> int:
    return int(round(agorot / 100)) * 100


def _hint(session: Session, filters: _Filters) -> CatalogValueFacet | None:
    if filters.subcategory or not filters.words:
        return None
    key = named_subcategory(list(filters.words))
    if key is None:
        return None
    count = session.scalar(
        _joined(_families()).where(CatalogItem.removed_at.is_(None), CatalogItem.subcategory == key)
    )
    return CatalogValueFacet(value=key, count=count) if count else None
