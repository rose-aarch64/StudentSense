"""Add google_done to the Google Tasks links.

`google_done` is whether Google had the task done at the last sync, whether
SurfSense sent it or read it back. It is backfilled from what each link's hash
says Google last received, not from the to-do's done state now: a tick made
here and not yet pushed would otherwise read as Google's, and the first pass
would undo it. A link whose hash matches neither state, or whose to-do is gone,
is left null, and a null link adopts nothing.

The column is added and dropped in place, never in batch mode: a batch rebuild
drops the table.

Revision ID: 0045
Revises: 0044
"""

from collections.abc import Sequence
from datetime import datetime
from types import SimpleNamespace

import sqlalchemy as sa

from alembic import op
from modules.google_tasks.mapping import content_hash, task_body
from modules.todos.models import TodoPriority

revision: str = "0045"
down_revision: str | Sequence[str] | None = "0044"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE google_task_links ADD COLUMN google_done BOOLEAN")
    connection = op.get_bind()
    rows = connection.execute(
        sa.text(
            "SELECT l.todo_id, l.content_hash, t.title, t.subject, t.priority, "
            "t.description, t.due_at "
            "FROM google_task_links l JOIN todos t ON t.id = l.todo_id"
        )
    ).all()
    for todo_id, stored, title, subject, priority, description, due_at in rows:
        fields = {
            "title": title,
            "subject": subject,
            "priority": TodoPriority(priority),
            "description": description,
            "due_at": datetime.fromisoformat(due_at) if due_at else None,
        }
        as_done = content_hash(task_body(SimpleNamespace(**fields, done_at=datetime.now())))
        as_open = content_hash(task_body(SimpleNamespace(**fields, done_at=None)))
        if stored == as_done:
            state = 1
        elif stored == as_open:
            state = 0
        else:
            continue
        connection.execute(
            sa.text("UPDATE google_task_links SET google_done = :state WHERE todo_id = :id"),
            {"state": state, "id": todo_id},
        )


def downgrade() -> None:
    op.execute("ALTER TABLE google_task_links DROP COLUMN google_done")
