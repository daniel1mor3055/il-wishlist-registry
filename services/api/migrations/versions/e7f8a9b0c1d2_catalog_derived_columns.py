"""Derived catalog columns for browsing by need (D66).

Revision ID: e7f8a9b0c1d2
Revises: d6e7f8a9b0c1
Create Date: 2026-12-05 00:00:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e7f8a9b0c1d2"
down_revision: str | None = "d6e7f8a9b0c1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("catalog_items", sa.Column("subcategory", sa.String(40), nullable=True))
    op.add_column("catalog_items", sa.Column("brand_key", sa.String(120), nullable=True))
    op.add_column("catalog_items", sa.Column("family_key", sa.String(64), nullable=True))
    op.add_column("catalog_items", sa.Column("model_key", sa.String(120), nullable=True))
    op.add_column("catalog_items", sa.Column("rank_score", sa.Float(), nullable=True))
    op.create_index("ix_catalog_items_subcategory", "catalog_items", ["subcategory"])
    op.create_index("ix_catalog_items_family_key", "catalog_items", ["family_key"])


def downgrade() -> None:
    op.drop_index("ix_catalog_items_family_key", table_name="catalog_items")
    op.drop_index("ix_catalog_items_subcategory", table_name="catalog_items")
    for column in ("rank_score", "model_key", "family_key", "brand_key", "subcategory"):
        op.drop_column("catalog_items", column)
