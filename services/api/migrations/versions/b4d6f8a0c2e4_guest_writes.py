"""Guest writes by hashed client IP, counted against the hourly guest caps.

Revision ID: b4d6f8a0c2e4
Revises: a9c1e3b5d7f2
Create Date: 2026-12-14 15:00:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b4d6f8a0c2e4"
down_revision: str | None = "a9c1e3b5d7f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "guest_writes",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("registry_id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(length=12), nullable=False),
        sa.Column("ip_hash", sa.String(length=64), nullable=False),
        sa.Column("units", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "kind IN ('hold', 'contribution', 'blessing')", name="ck_guest_write_kind"
        ),
        sa.CheckConstraint("units >= 1", name="ck_guest_write_units"),
        sa.ForeignKeyConstraint(["registry_id"], ["registries.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_guest_writes_registry_ip",
        "guest_writes",
        ["registry_id", "ip_hash", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_guest_writes_registry_ip", table_name="guest_writes")
    op.drop_table("guest_writes")
