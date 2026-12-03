from datetime import datetime

from sqlalchemy import CheckConstraint, false, func
from sqlalchemy.orm import Mapped, mapped_column

from shared.db import Base


class GoogleTasksConnection(Base):
    """One row: the user's own Google OAuth client and the sign-in that pushes to-dos."""

    __tablename__ = "google_tasks_connection"
    __table_args__ = (CheckConstraint("id = 1", name="singleton"),)

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    client_id: Mapped[str]
    # Both secrets are encrypted with the install's secret, as a provider's key is.
    client_secret_ciphertext: Mapped[bytes]
    # Null until the sign-in finishes.
    refresh_token_ciphertext: Mapped[bytes | None]
    # Google's id of the list named SurfSense, once it exists.
    list_id: Mapped[str | None]
    # Turned on when a sign-in finishes: the timer pushes with nobody there.
    auto_push: Mapped[bool] = mapped_column(server_default=false())
    # When the last pass succeeded, and the code of how the last one failed.
    pushed_at: Mapped[datetime | None]
    push_error: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )


class GoogleTaskLink(Base):
    """Which Google task a to-do became.

    `todo_id` has no foreign key on purpose: a deleted to-do must leave its link
    behind, so the next pass can delete the Google task it made.
    """

    __tablename__ = "google_task_links"

    todo_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    google_task_id: Mapped[str]
    # Hash of the body last pushed, so an unchanged to-do makes no request.
    content_hash: Mapped[str]
    # Whether Google had the task done at the last sync, sent or read back. Null
    # for a link whose to-do was gone when this column was added.
    google_done: Mapped[bool | None]
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )
