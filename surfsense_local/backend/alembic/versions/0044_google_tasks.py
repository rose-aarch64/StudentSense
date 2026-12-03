"""Add the Google Tasks connection and the links from to-dos to Google tasks.

The connection is one row, like Canvas's. The links have no foreign key to
`todos`: a deleted to-do leaves its link, so the next push can delete the Google
task.

Revision ID: 0044
Revises: 0043
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0044"
down_revision: str | Sequence[str] | None = "0043"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "google_tasks_connection",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("client_id", sa.String(), nullable=False),
        sa.Column("client_secret_ciphertext", sa.LargeBinary(), nullable=False),
        sa.Column("refresh_token_ciphertext", sa.LargeBinary(), nullable=True),
        sa.Column("list_id", sa.String(), nullable=True),
        sa.Column("auto_push", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("pushed_at", sa.DateTime(), nullable=True),
        sa.Column("push_error", sa.String(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.CheckConstraint("id = 1", name=op.f("ck_google_tasks_connection_singleton")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_google_tasks_connection")),
    )
    op.create_table(
        "google_task_links",
        sa.Column("todo_id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("google_task_id", sa.String(), nullable=False),
        sa.Column("content_hash", sa.String(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("todo_id", name=op.f("pk_google_task_links")),
    )


def downgrade() -> None:
    op.drop_table("google_task_links")
    op.drop_table("google_tasks_connection")
