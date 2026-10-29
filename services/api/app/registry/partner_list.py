"""What happens to a list when its owner joins someone else's (D65).

Guest history lives in gifting, and this package must not import it, so the
check is SQL against those tables.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.registry.models import Registry


def release_owned_list(session: Session, couple_id: UUID) -> bool:
    """Unpublish a list that has guest history; delete one that does not.

    Returns whether the list was kept. A kept list stays on its couple, unpublished.
    """
    registry = session.scalar(select(Registry).where(Registry.couple_id == couple_id))
    if registry is None:
        return False
    if _has_guest_history(session, registry.id):
        registry.published_at = None
        session.flush()
        return True
    for item in list(registry.items):
        session.delete(item)
    session.delete(registry)
    session.flush()
    return False


def _has_guest_history(session: Session, registry_id: UUID) -> bool:
    found = session.execute(
        text(
            """
            SELECT EXISTS (
                SELECT 1 FROM reservations WHERE registry_id = :registry_id
            ) OR EXISTS (
                SELECT 1 FROM contributions WHERE registry_id = :registry_id
            ) OR EXISTS (
                SELECT 1 FROM blessings WHERE registry_id = :registry_id
            )
            """
        ),
        {"registry_id": registry_id},
    ).scalar()
    return bool(found)
