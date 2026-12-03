import hashlib
import json
from datetime import datetime

from modules.todos.board.layout import local_time
from modules.todos.models import Todo, TodoPriority


def due_date(due_at: datetime | None) -> str | None:
    """The to-do's date in the board's zone, as Google keeps it: a date at 00:00 UTC.

    Google drops the time of day, so the date must be the user's own, or an
    evening due time lands on the next day.
    """
    if due_at is None:
        return None
    return f"{local_time(due_at).date().isoformat()}T00:00:00.000Z"


def notes(
    subject: str | None, priority: TodoPriority, description: str | None
) -> str | None:
    """What Google has no field for: the subject, a priority that is not the default."""
    header = [subject] if subject else []
    if priority is not TodoPriority.MEDIUM:
        header.append(f"{priority.value} priority")
    text = "\n".join(header)
    if description:
        text = f"{text}\n\n{description}" if text else description
    return text or None


def task_body(todo: Todo) -> dict:
    """Every mapped field, absent ones as None so a patch clears them."""
    return {
        "title": todo.title,
        "notes": notes(todo.subject, todo.priority, todo.description),
        "due": due_date(todo.due_at),
        "status": "completed" if todo.done_at else "needsAction",
    }


def content_hash(body: dict) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
