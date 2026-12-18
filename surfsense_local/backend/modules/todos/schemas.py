from datetime import datetime
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    PositiveInt,
    StringConstraints,
    computed_field,
    model_validator,
)

from modules.todos.models import TodoPriority, TodoSource

# Stripped before the length check, so a title of spaces fails rather than
# becoming a row the list renders as blank.
TodoTitle = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]
# Same rule: a blank subject would render as an empty tag. Clients send null
# for none.
TodoSubject = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
TodoDescription = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)
]


def _in_use(due: datetime) -> datetime:
    if not FIRST_YEAR <= due.year <= LAST_YEAR:
        raise ValueError(f"due date must fall in {FIRST_YEAR} to {LAST_YEAR}")
    return due


# A half-typed date box gives year 1, and Google Tasks refuses such a date.
FIRST_YEAR, LAST_YEAR = 1970, 2100
TodoDue = Annotated[datetime, AfterValidator(_in_use)]


class TodoCreate(BaseModel):
    """A task the user writes. A source's tasks are made by its sync, not here."""

    model_config = ConfigDict(extra="forbid")

    title: TodoTitle
    subject: TodoSubject | None = None
    priority: TodoPriority = TodoPriority.MEDIUM
    description: TodoDescription | None = None
    due_at: TodoDue | None = None
    workspace_id: PositiveInt | None = None


class TodoUpdate(BaseModel):
    """Fields a client may change. Unset fields are left alone; a null `due_at`
    clears the date."""

    model_config = ConfigDict(extra="forbid")

    title: TodoTitle | None = None
    subject: TodoSubject | None = None
    priority: TodoPriority | None = None
    description: TodoDescription | None = None
    due_at: TodoDue | None = None
    done: bool | None = None

    @model_validator(mode="after")
    def _title_is_never_cleared(self) -> Self:
        if "title" in self.model_fields_set and self.title is None:
            raise ValueError("title cannot be null")
        if "priority" in self.model_fields_set and self.priority is None:
            raise ValueError("priority cannot be null")
        if "done" in self.model_fields_set and self.done is None:
            raise ValueError("done cannot be null")
        return self


class TodoRead(BaseModel):
    """A task as the API returns it."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    workspace_id: int | None
    title: str
    subject: str | None
    priority: TodoPriority
    description: str | None
    due_at: datetime | None
    done_at: datetime | None
    source: TodoSource
    source_key: str | None
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def done(self) -> bool:
        return self.done_at is not None
