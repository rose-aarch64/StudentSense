"""Remember which to-dos have a due date the user set.

A Canvas sync rewrites every task's due date, which undid a date the user had
moved. `due_edited` marks the tasks whose date the user changed, so the sync
leaves them alone. Existing rows start false.

The column is added and dropped in place, never in batch mode: a batch rebuild
drops the table.

Revision ID: 0047
Revises: 0046
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0047"
down_revision: str | Sequence[str] | None = "0046"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE todos ADD COLUMN due_edited BOOLEAN NOT NULL DEFAULT 0")


def downgrade() -> None:
    op.execute("ALTER TABLE todos DROP COLUMN due_edited")
