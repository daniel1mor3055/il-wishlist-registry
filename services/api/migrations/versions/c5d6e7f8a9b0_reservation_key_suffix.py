"""Reservation idempotency keys fit a `{key}:{i}` suffix (D63).

Revision ID: c5d6e7f8a9b0
Revises: b8c9d0e1f2a3
Create Date: 2026-10-30 00:00:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c5d6e7f8a9b0"
down_revision: str | None = "b8c9d0e1f2a3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "reservations",
        "idempotency_key",
        existing_type=sa.String(length=64),
        type_=sa.String(length=80),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "reservations",
        "idempotency_key",
        existing_type=sa.String(length=80),
        type_=sa.String(length=64),
        existing_nullable=False,
    )
