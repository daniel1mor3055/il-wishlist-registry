"""catalog columns for a full store sync

Revision ID: f1a2b3c4d5e6
Revises: e6f7a8b9c0d1
Create Date: 2026-10-29 22:00:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f1a2b3c4d5e6"
down_revision: str | None = "e6f7a8b9c0d1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CATEGORIES = "('linens', 'feeding', 'mobility', 'bath', 'clothing', 'toys', 'other')"
_CATEGORIES_PREVIOUS = "('linens', 'feeding', 'mobility', 'bath', 'clothing', 'toys')"


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.add_column("catalog_items", sa.Column("handle", sa.String(length=500), nullable=True))
    op.add_column("catalog_items", sa.Column("product_type", sa.String(length=255), nullable=True))
    op.add_column("catalog_items", sa.Column("tags", postgresql.JSONB(), nullable=True))
    op.add_column("catalog_items", sa.Column("variants", postgresql.JSONB(), nullable=True))
    op.add_column(
        "catalog_items",
        sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "catalog_items",
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "catalog_items",
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.drop_constraint("ck_catalog_category", "catalog_items", type_="check")
    op.create_check_constraint(
        "ck_catalog_category",
        "catalog_items",
        f"category IN {_CATEGORIES}",
    )
    op.create_index(
        "ix_catalog_items_title_trgm",
        "catalog_items",
        ["title"],
        unique=False,
        postgresql_using="gin",
        postgresql_ops={"title": "gin_trgm_ops"},
    )
    op.create_index(
        "ix_catalog_items_source_title_trgm",
        "catalog_items",
        ["source_title"],
        unique=False,
        postgresql_using="gin",
        postgresql_ops={"source_title": "gin_trgm_ops"},
    )


def downgrade() -> None:
    op.drop_index("ix_catalog_items_source_title_trgm", table_name="catalog_items")
    op.drop_index("ix_catalog_items_title_trgm", table_name="catalog_items")
    op.drop_constraint("ck_catalog_category", "catalog_items", type_="check")
    op.create_check_constraint(
        "ck_catalog_category",
        "catalog_items",
        f"category IN {_CATEGORIES_PREVIOUS}",
    )
    op.drop_column("catalog_items", "removed_at")
    op.drop_column("catalog_items", "last_seen_at")
    op.drop_column("catalog_items", "source_updated_at")
    op.drop_column("catalog_items", "variants")
    op.drop_column("catalog_items", "tags")
    op.drop_column("catalog_items", "product_type")
    op.drop_column("catalog_items", "handle")
