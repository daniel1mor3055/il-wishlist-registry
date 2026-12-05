"""Mail sends, counted against the pilot's send caps (D69).

Revision ID: 3c9e5a7b1d24
Revises: e7f8a9b0c1d2
Create Date: 2026-12-05 21:00:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "3c9e5a7b1d24"
down_revision: str | None = "e7f8a9b0c1d2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "mail_sends",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("recipient", sa.String(length=320), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("kind IN ('login', 'invite')", name="ck_mail_send_kind"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_mail_sends_recipient_created", "mail_sends", ["recipient", "created_at"])
    op.create_index("ix_mail_sends_created", "mail_sends", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_mail_sends_created", table_name="mail_sends")
    op.drop_index("ix_mail_sends_recipient_created", table_name="mail_sends")
    op.drop_table("mail_sends")
