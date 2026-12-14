"""A store product without a photo is still a product; the card shows its category glyph.

Revision ID: a9c1e3b5d7f2
Revises: 3c9e5a7b1d24
Create Date: 2026-12-14 00:00:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a9c1e3b5d7f2"
down_revision: str | None = "3c9e5a7b1d24"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("catalog_items", "image_url", existing_type=sa.String(500), nullable=True)


def downgrade() -> None:
    op.execute("DELETE FROM catalog_items WHERE image_url IS NULL")
    op.alter_column("catalog_items", "image_url", existing_type=sa.String(500), nullable=False)
