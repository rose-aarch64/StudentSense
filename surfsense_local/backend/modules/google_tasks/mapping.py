import hashlib
import json
from datetime import UTC, date, datetime, time

from modules.todos.board.layout import BOARD_ZONE, local_time
from modules.todos.models import Todo, TodoPriority

# What a to-do's route allows; the database does not enforce either.
TITLE_MAX = 500
DESCRIPTION_MAX = 5000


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


def due_at_from(due: str | None) -> datetime | None:
    """A Google `due` as a to-do's `due_at`: 11:59 PM on that date in the board's zone.

    Google keeps only the date, and a to-do's due moment is read back through the
    board's zone, so the end of that day maps to the same date and shows as due
    that day, as a Canvas due time does. The moment is stored naive, in UTC.
    """
    if due is None:
        return None
    end_of_day = datetime.combine(date.fromisoformat(due[:10]), time(23, 59), BOARD_ZONE)
    return end_of_day.astimezone(UTC).replace(tzinfo=None)


def google_body(task: dict) -> dict:
    """A Google task in the shape of `task_body`, so the two hash alike when equal."""
    return {
        "title": task.get("title", ""),
        "notes": task.get("notes") or None,
        "due": task.get("due") or None,
        "status": task.get("status", "needsAction"),
    }


def completed_at(task: dict, now: datetime) -> datetime:
    """When Google says a task was completed, or `now` when it names no time."""
    completed = task.get("completed")
    if completed:
        return datetime.fromisoformat(completed).astimezone(UTC)
    return now


def google_updated(task: dict) -> datetime | None:
    """When Google says a task last changed, or None when it names no time."""
    stamp = task.get("updated")
    return datetime.fromisoformat(stamp).astimezone(UTC) if stamp else None


def adopt_google(todo: Todo, task: dict, now: datetime) -> None:
    """Copy every mapped field of a Google task onto its to-do.

    The date is kept when Google's is the same day, so the time of day survives.
    shortcut: notes edited above the subject and priority lines land whole in the
    description and settle after one more push, when a parser is worth writing.
    """
    body = google_body(task)
    if body["title"].strip():
        todo.title = body["title"].strip()[:TITLE_MAX]
    if body["due"] != due_date(todo.due_at):
        todo.due_at = due_at_from(body["due"])
        todo.due_edited = True
    if body["notes"] != notes(todo.subject, todo.priority, todo.description):
        header = notes(todo.subject, todo.priority, None) or ""
        text = (body["notes"] or "").removeprefix(header).lstrip("\n")
        todo.description = text[:DESCRIPTION_MAX] if text.strip() else None
    done = body["status"] == "completed"
    if done != (todo.done_at is not None):
        todo.done_at = completed_at(task, now) if done else None


def todo_fields(task: dict, now: datetime) -> dict | None:
    """What a new to-do takes from a Google task, or None while its title is blank."""
    title = (task.get("title") or "").strip()
    if not title:
        return None
    notes_text = task.get("notes") or ""
    done = task.get("status") == "completed"
    return {
        "title": title[:TITLE_MAX],
        # A blank description is refused by the route, so a blank note is none.
        "description": notes_text[:DESCRIPTION_MAX] if notes_text.strip() else None,
        "due_at": due_at_from(task.get("due")),
        "done_at": completed_at(task, now) if done else None,
    }
