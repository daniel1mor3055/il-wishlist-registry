"""Track mail source budgets and identify public-only links for rollback."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c5e7a9b1d3f6"
down_revision: str | None = "b4d6f8a0c2e4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("mail_sends", sa.Column("source_hash", sa.String(64), nullable=True))
    op.create_index("ix_mail_sends_source_created", "mail_sends", ["source_hash", "created_at"])
    op.add_column(
        "login_tokens",
        sa.Column("public_signup", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("login_tokens", "public_signup")
    op.drop_index("ix_mail_sends_source_created", table_name="mail_sends")
    op.drop_column("mail_sends", "source_hash")
