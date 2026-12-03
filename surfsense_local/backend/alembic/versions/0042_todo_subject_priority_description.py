"""Add a subject, a priority and a description to the to-do list.

Columns are added and dropped in place, never in batch mode: a batch rebuild
drops the table, and with foreign keys on that cascades into dependent rows.

Revision ID: 0042
Revises: 0041
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0042"
down_revision: str | Sequence[str] | None = "0041"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("todos", sa.Column("subject", sa.String(), nullable=True))
    op.add_column("todos", sa.Column("description", sa.String(), nullable=True))
    op.add_column(
        "todos",
        sa.Column(
            "priority",
            sa.Enum(
                "low",
                "medium",
                "high",
                name="todopriority",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="medium",
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("todos", "priority")
    op.drop_column("todos", "description")
    op.drop_column("todos", "subject")
