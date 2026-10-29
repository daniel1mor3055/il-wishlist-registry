"""registry cover uploads

Bytes live in Postgres until deploy storage is revisited (D64).

Revision ID: a7b8c9d0e1f2
Revises: f2b3c4d5e6f7
Create Date: 2026-10-29 22:00:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a7b8c9d0e1f2"
down_revision: str | None = "f2b3c4d5e6f7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("registries", sa.Column("cover_preset", sa.String(length=40), nullable=True))
    op.add_column(
        "registries",
        sa.Column("cover_focus_x", sa.Float(), server_default=sa.text("0.5"), nullable=False),
    )
    op.add_column(
        "registries",
        sa.Column("cover_focus_y", sa.Float(), server_default=sa.text("0.5"), nullable=False),
    )
    op.add_column(
        "registries",
        sa.Column("cover_zoom", sa.Float(), server_default=sa.text("1"), nullable=False),
    )
    op.create_check_constraint(
        "ck_registry_cover_focus_x",
        "registries",
        "cover_focus_x >= 0 AND cover_focus_x <= 1",
    )
    op.create_check_constraint(
        "ck_registry_cover_focus_y",
        "registries",
        "cover_focus_y >= 0 AND cover_focus_y <= 1",
    )
    op.create_check_constraint(
        "ck_registry_cover_zoom",
        "registries",
        "cover_zoom >= 1 AND cover_zoom <= 3",
    )
    op.create_table(
        "registry_covers",
        sa.Column("registry_id", sa.UUID(), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("mime", sa.String(length=40), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["registry_id"], ["registries.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("registry_id"),
    )


def downgrade() -> None:
    op.drop_table("registry_covers")
    op.drop_constraint("ck_registry_cover_zoom", "registries", type_="check")
    op.drop_constraint("ck_registry_cover_focus_y", "registries", type_="check")
    op.drop_constraint("ck_registry_cover_focus_x", "registries", type_="check")
    op.drop_column("registries", "cover_zoom")
    op.drop_column("registries", "cover_focus_y")
    op.drop_column("registries", "cover_focus_x")
    op.drop_column("registries", "cover_preset")
