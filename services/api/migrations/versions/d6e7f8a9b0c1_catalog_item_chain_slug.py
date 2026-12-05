"""Items added from the catalog carry their chain slug, as pasted ones already do (D62).

Revision ID: d6e7f8a9b0c1
Revises: c5d6e7f8a9b0
Create Date: 2026-12-05 00:00:00.000000+00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "d6e7f8a9b0c1"
down_revision: str | None = "c5d6e7f8a9b0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "UPDATE registry_items ri SET chain_slug = c.slug "
        "FROM chains c "
        "WHERE ri.chain_slug IS NULL AND ri.external_id IS NOT NULL "
        "AND ri.kind = 'product' AND ri.chain_name_he = c.name_he"
    )


def downgrade() -> None:
    pass
