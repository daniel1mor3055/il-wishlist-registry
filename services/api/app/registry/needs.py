"""The add screen's home: needs by department, what the list already covers (D66).

Lives in registry because ✓ joins the couple's items to the catalog, and catalog
imports nothing internal. `older` needs feed search suggestions only, not the home.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.catalog.schemas import CatalogChainFacet
from app.catalog.service import chain_totals, need_stats, subcategories_of
from app.catalog.taxonomy import DEPARTMENTS, SUBCATEGORIES
from app.identity.models import Couple
from app.registry.owner_schemas import WireModel
from app.registry.owner_service import _load

_WHEN_ORDER = {"day_one": 0, "early": 1, "later": 2}


class Need(BaseModel):
    model_config = WireModel

    key: str
    essential: bool
    when: Literal["day_one", "early", "later"]
    older: bool
    #: What an empty need searches for instead.
    query: str
    terms: list[str]
    total: int
    on_list: bool
    thumbnails: list[str]


class NeedDepartment(BaseModel):
    model_config = WireModel

    key: str
    needs: list[Need]


class NeedsEssentials(BaseModel):
    model_config = WireModel

    done: int
    total: int


class NeedsPage(BaseModel):
    model_config = WireModel

    due_date: date | None
    #: Store chips; need totals and thumbnails count only `selected` when it is set.
    chains: list[CatalogChainFacet]
    selected: list[str]
    essentials: NeedsEssentials
    departments: list[NeedDepartment]


def needs_page(session: Session, *, couple: Couple, chains: list[str] | None = None) -> NeedsPage:
    registry = _load(session, couple)
    products = {
        (item.chain_slug, item.external_id)
        for item in registry.items
        if item.is_active and item.chain_slug and item.external_id
    }
    covered = subcategories_of(session, products)
    stores = chain_totals(session)
    selected = [slug for slug in dict.fromkeys(chains or []) if slug in {c.slug for c in stores}]
    stats = need_stats(session, chains=selected)

    departments = []
    for department in DEPARTMENTS:
        subs = [s for s in SUBCATEGORIES if s.department == department]
        subs.sort(key=lambda s: (s.older, not s.essential, _WHEN_ORDER[s.when]))
        needs = []
        for sub in subs:
            found = stats.get(sub.key)
            needs.append(
                Need(
                    key=sub.key,
                    essential=sub.essential,
                    when=sub.when,
                    older=sub.older,
                    query=sub.terms[0] if sub.terms else "",
                    terms=list(sub.terms),
                    total=found.total if found else 0,
                    on_list=sub.key in covered,
                    thumbnails=list(found.thumbnails) if found else [],
                )
            )
        departments.append(NeedDepartment(key=department, needs=needs))

    essentials = [s.key for s in SUBCATEGORIES if s.essential]
    return NeedsPage(
        due_date=registry.due_date,
        chains=stores,
        selected=selected,
        essentials=NeedsEssentials(
            done=sum(1 for key in essentials if key in covered), total=len(essentials)
        ),
        departments=departments,
    )
