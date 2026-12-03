"""Add google_done to the Google Tasks links.

`google_done` is whether Google had the task done at the last sync, whether
SurfSense sent it or read it back. It is backfilled from each linked to-do's
current done state, which matches Google when the last push succeeded, and left
null for a link whose to-do is gone.

The column is added and dropped in place, never in batch mode: a batch rebuild
drops the table.

Revision ID: 0045
Revises: 0044
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0045"
down_revision: str | Sequence[str] | None = "0044"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE google_task_links ADD COLUMN google_done BOOLEAN")
    op.execute(
        "UPDATE google_task_links SET google_done = ("
        "SELECT todos.done_at IS NOT NULL FROM todos "
        "WHERE todos.id = google_task_links.todo_id)"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE google_task_links DROP COLUMN google_done")
