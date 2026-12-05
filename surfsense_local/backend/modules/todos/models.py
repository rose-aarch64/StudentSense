import enum
from datetime import datetime

from sqlalchemy import ForeignKey, Index, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from shared.db import Base, text_enum


class TodoSource(enum.Enum):
    MANUAL = "manual"
    CANVAS = "canvas"


class TodoPriority(enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Todo(Base):
    __tablename__ = "todos"
    __table_args__ = (
        # How a sync finds the task it made; NULL keys, the manual tasks, may repeat.
        UniqueConstraint("source", "source_key"),
        Index("todos_workspace", "workspace_id"),
        # A deleted to-do's id is never handed out again: a Google Tasks link names
        # a to-do by id and can outlive it.
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # A task about no class has none; deleting a workspace deletes its tasks.
    workspace_id: Mapped[int | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE")
    )
    title: Mapped[str]
    # A label the user groups tasks by, such as "World/Peace in the pacific".
    subject: Mapped[str | None]
    priority: Mapped[TodoPriority] = mapped_column(
        text_enum(TodoPriority), server_default=TodoPriority.MEDIUM.value
    )
    description: Mapped[str | None]
    due_at: Mapped[datetime | None]
    # Set once the user changes the due date; a sync then leaves the date alone.
    due_edited: Mapped[bool] = mapped_column(server_default="0")
    done_at: Mapped[datetime | None]
    source: Mapped[TodoSource] = mapped_column(
        text_enum(TodoSource), server_default=TodoSource.MANUAL.value
    )
    source_key: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )
