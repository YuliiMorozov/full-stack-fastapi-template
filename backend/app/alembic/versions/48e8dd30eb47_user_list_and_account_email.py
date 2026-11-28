"""Add users index and email queue

Adds a (created_at DESC, id DESC) index for the user list and an
account_email table used as a retry queue for account emails.

Revision ID: 48e8dd30eb47
Revises: b7c2d4e8f1a3
Create Date: 2026-11-28 15:00:00.000000

"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "48e8dd30eb47"
down_revision = "b7c2d4e8f1a3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_user_created_at_id",
        "user",
        [sa.text("created_at DESC NULLS LAST"), sa.text("id DESC")],
    )
    op.create_table(
        "account_email",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
    )
    op.create_index("ix_account_email_next_attempt_at", "account_email", ["next_attempt_at"])


def downgrade() -> None:
    op.drop_table("account_email")
    op.drop_index("ix_user_created_at_id", table_name="user")
