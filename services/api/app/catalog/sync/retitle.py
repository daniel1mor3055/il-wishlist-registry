"""Re-derive stored catalog titles after a title-rule change, with no network.

The sync only refetches products whose sitemap date moved, so a new rule would
otherwise wait for the shop to touch each product. Registry items are copies and stay.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.catalog.models import CatalogItem
from app.catalog.sync.parse import derive_titles


def retitle(session: Session) -> int:
    changed = 0
    for item in session.execute(select(CatalogItem)).scalars():
        title, source_title, _cleaned = derive_titles(item.source_title or item.title)
        if title is None or (title, source_title) == (item.title, item.source_title):
            continue
        item.title = title
        item.source_title = source_title
        changed += 1
    return changed


def main() -> int:
    from app.db import SessionFactory

    with SessionFactory() as session:
        changed = retitle(session)
        session.commit()
    print(f"retitled {changed} catalog items")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
