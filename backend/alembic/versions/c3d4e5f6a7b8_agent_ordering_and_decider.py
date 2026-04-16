"""agent display_order + is_decider with backfill

Revision ID: c3d4e5f6a7b8
Revises: b2c1d4e5f6a7
Create Date: 2026-04-16

Makes the agent workflow role-agnostic. Adds:
  - agents.display_order  (speaking order in discussion rounds)
  - agents.is_decider     (writes the final summary; one per team)

Backfills existing teams using the legacy 5-role convention:
  pm:0, engineer:1, marketing:2, finance:3, ceo:4 — and ceo as decider.

Adds a partial unique index enforcing exactly one decider per team.
"""
from alembic import op
import sqlalchemy as sa


revision = "c3d4e5f6a7b8"
down_revision = "b2c1d4e5f6a7"
branch_labels = None
depends_on = None


_LEGACY_ORDER = {
    "pm": 0,
    "engineer": 1,
    "marketing": 2,
    "finance": 3,
    "ceo": 4,
}


def upgrade() -> None:
    op.add_column(
        "agents",
        sa.Column(
            "display_order",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "agents",
        sa.Column(
            "is_decider",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    # Backfill ordering for the legacy 5-role convention
    for role, order in _LEGACY_ORDER.items():
        op.execute(
            f"UPDATE agents SET display_order = {order} WHERE role = '{role}'"
        )
    op.execute("UPDATE agents SET is_decider = TRUE WHERE role = 'ceo'")

    # Drop the server defaults so future inserts must be explicit
    op.alter_column("agents", "display_order", server_default=None)
    op.alter_column("agents", "is_decider", server_default=None)

    # Exactly one decider per team
    op.execute(
        "CREATE UNIQUE INDEX ix_agents_one_decider_per_team "
        "ON agents (team_id) WHERE is_decider = TRUE"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_agents_one_decider_per_team")
    op.drop_column("agents", "is_decider")
    op.drop_column("agents", "display_order")
