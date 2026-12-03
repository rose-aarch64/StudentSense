"""Add a hidden flag to workspaces, for the one the Today chat lives in.

The column is added and dropped in place, never in batch mode: a batch rebuild
drops the table, and with foreign keys on that cascades into dependent rows.

Revision ID: 0043
Revises: 0042
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0043"
down_revision: str | Sequence[str] | None = "0042"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "workspaces",
        sa.Column(
            "hidden", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
    )


def downgrade() -> None:
    op.drop_column("workspaces", "hidden")
