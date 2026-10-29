"""Couple members and partner invites.

One owner and at most one partner (D65). Existing couple emails become owners.
`sessions.member_id` stays null on rows from before this revision; null means the owner.

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
Create Date: 2026-10-29 22:30:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b8c9d0e1f2a3"
down_revision: str | None = "a7b8c9d0e1f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "couple_members",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("couple_id", sa.UUID(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=10), nullable=False),
        sa.Column(
            "joined_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("role IN ('owner', 'partner')", name="ck_couple_member_role"),
        sa.ForeignKeyConstraint(["couple_id"], ["couples.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_couple_members_couple", "couple_members", ["couple_id"])
    op.create_index(
        "uq_couple_members_one_owner",
        "couple_members",
        ["couple_id"],
        unique=True,
        postgresql_where=sa.text("role = 'owner'"),
    )
    op.create_index(
        "uq_couple_members_one_partner",
        "couple_members",
        ["couple_id"],
        unique=True,
        postgresql_where=sa.text("role = 'partner'"),
    )
    op.execute(
        sa.text(
            """
            INSERT INTO couple_members (id, couple_id, email, role, joined_at)
            SELECT gen_random_uuid(), id, lower(btrim(email)), 'owner', created_at
              FROM couples
             WHERE email IS NOT NULL AND btrim(email) <> ''
            """
        )
    )

    op.create_table(
        "couple_invites",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("couple_id", sa.UUID(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("declined_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["couple_id"], ["couples.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_couple_invites_couple", "couple_invites", ["couple_id"])
    op.create_index(
        "uq_couple_invites_one_open",
        "couple_invites",
        ["couple_id"],
        unique=True,
        postgresql_where=sa.text(
            "accepted_at IS NULL AND declined_at IS NULL AND cancelled_at IS NULL"
        ),
    )

    op.add_column("sessions", sa.Column("member_id", sa.UUID(), nullable=True))
    op.create_foreign_key(
        "fk_sessions_member_id",
        "sessions",
        "couple_members",
        ["member_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_sessions_member", "sessions", ["member_id"])


def downgrade() -> None:
    op.drop_index("ix_sessions_member", table_name="sessions")
    op.drop_constraint("fk_sessions_member_id", "sessions", type_="foreignkey")
    op.drop_column("sessions", "member_id")

    op.drop_index("uq_couple_invites_one_open", table_name="couple_invites")
    op.drop_index("ix_couple_invites_couple", table_name="couple_invites")
    op.drop_table("couple_invites")

    op.drop_index("uq_couple_members_one_partner", table_name="couple_members")
    op.drop_index("uq_couple_members_one_owner", table_name="couple_members")
    op.drop_index("ix_couple_members_couple", table_name="couple_members")
    op.drop_table("couple_members")
