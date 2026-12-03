"""Never hand a deleted to-do's id to another to-do.

SQLite gives a plain integer primary key the next number after the highest row,
so deleting the newest to-do frees its id for the next one. A Google Tasks link
names a to-do by that id, and a link that outlives its to-do (the push deletes
the Google task, then the link) would then point at a stranger, or collide with
the new to-do's own link. `AUTOINCREMENT` keeps a counter that only rises.

The table is rebuilt in batch mode. Nothing references `todos`, so the rebuild
cascades into no other table. The counter starts above both the highest to-do id
and the highest id a link still names, since ids freed before this revision are
the ones that could otherwise come back.

Revision ID: 0046
Revises: 0045
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0046"
down_revision: str | Sequence[str] | None = "0045"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table(
        "todos", recreate="always", table_kwargs={"sqlite_autoincrement": True}
    ):
        pass
    connection = op.get_bind()
    highest = connection.execute(
        sa.text(
            "SELECT MAX((SELECT COALESCE(MAX(id), 0) FROM todos), "
            "(SELECT COALESCE(MAX(todo_id), 0) FROM google_task_links))"
        )
    ).scalar()
    connection.execute(sa.text("DELETE FROM sqlite_sequence WHERE name = 'todos'"))
    if highest:
        connection.execute(
            sa.text("INSERT INTO sqlite_sequence(name, seq) VALUES ('todos', :seq)"),
            {"seq": highest},
        )


def downgrade() -> None:
    with op.batch_alter_table(
        "todos", recreate="always", table_kwargs={"sqlite_autoincrement": False}
    ):
        pass
