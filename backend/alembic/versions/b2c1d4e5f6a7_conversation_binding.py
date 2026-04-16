"""conversation binding fields + partial unique on channel_id

Revision ID: b2c1d4e5f6a7
Revises: 7d795f0d0011
Create Date: 2026-04-13

Adds columns used by the web app to bind a Discord channel to a team:
  - guild_id
  - bound_by_user_id
  - bound_at
  - title

Also enforces the "1 active conversation per channel" rule with a
partial unique index on channel_id WHERE status = 'active'.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "b2c1d4e5f6a7"
down_revision = "7d795f0d0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "conversations",
        sa.Column("guild_id", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "conversations",
        sa.Column("bound_by_user_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "conversations",
        sa.Column("bound_at", sa.DateTime(), nullable=True),
    )
    op.add_column(
        "conversations",
        sa.Column("title", sa.String(length=200), nullable=True),
    )
    op.create_foreign_key(
        "fk_conversations_bound_by_user_id_users",
        "conversations",
        "users",
        ["bound_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # Postgres partial unique index — one active conversation per channel.
    # Ended conversations are free to exist in the same channel.
    op.execute(
        "CREATE UNIQUE INDEX ix_conversations_active_channel "
        "ON conversations (channel_id) WHERE status = 'active'"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_conversations_active_channel")
    op.drop_constraint(
        "fk_conversations_bound_by_user_id_users", "conversations", type_="foreignkey"
    )
    op.drop_column("conversations", "title")
    op.drop_column("conversations", "bound_at")
    op.drop_column("conversations", "bound_by_user_id")
    op.drop_column("conversations", "guild_id")
