from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from modules.google_tasks.mapping import (
    completed_at,
    content_hash,
    due_date,
    google_body,
    task_body,
    todo_fields,
)
from modules.google_tasks.models import GoogleTaskLink
from modules.todos.models import Todo, TodoPriority, TodoSource


@dataclass(frozen=True)
class PullResult:
    # To-dos made from tasks added in Google, to-dos whose done state followed
    # Google, and unlinked pairs linked by title and date.
    created: int
    adopted: int
    matched: int


def apply_google(
    factory: sessionmaker[Session], tasks: list[dict], *, now: datetime | None = None
) -> PullResult:
    """Bring the to-do list in line with what Google's list now holds.

    All of it is decided in one transaction, from the rows as they are then, so
    a change made here while Google was being read is a change made here. Only
    done state and new tasks come back; nothing else a task holds does.
    """
    now = now or datetime.now(UTC)
    with factory() as session:
        # A link counts even when its to-do is gone: the push deletes that
        # Google task, and reading must not make it a to-do again.
        links = {link.google_task_id: link for link in session.scalars(select(GoogleTaskLink))}
        matched = _match(session, tasks, links)
        adopted = _follow_done_state(session, tasks, links, now)
        created = _create(session, tasks, links, now)
        session.commit()
    return PullResult(created=created, adopted=adopted, matched=matched)


def _match(
    session: Session, tasks: list[dict], links: dict[str, GoogleTaskLink]
) -> int:
    """Pair unlinked tasks with unlinked to-dos of the same title and date.

    This is what stops disconnecting and connecting again from making every to-do
    twice, in Google or here. One to one, lowest to-do id first. The hash is that
    of Google's body, so a difference between the two sides is settled by the push.
    """
    linked_todos = {link.todo_id for link in links.values()}
    free = [
        todo
        for todo in session.scalars(select(Todo).order_by(Todo.id))
        if todo.id not in linked_todos
    ]
    matched = 0
    for task in tasks:
        if task["id"] in links:
            continue
        body = google_body(task)
        for todo in free:
            if todo.title == body["title"] and due_date(todo.due_at) == body["due"]:
                free.remove(todo)
                link = GoogleTaskLink(
                    todo_id=todo.id,
                    google_task_id=task["id"],
                    content_hash=content_hash(body),
                    google_done=body["status"] == "completed",
                )
                session.add(link)
                links[task["id"]] = link
                matched += 1
                break
    return matched


def _follow_done_state(
    session: Session,
    tasks: list[dict],
    links: dict[str, GoogleTaskLink],
    now: datetime,
) -> int:
    """Adopt a tick or an untick made in Google, unless this side already differs.

    `G` is Google's done state, `L` what Google last showed, `D` this to-do's. A
    difference from `L` means Google changed. Then `D` either still matches `L`,
    so Google's change is adopted, or already matches `G`, so the two agree.
    """
    adopted = 0
    for task in tasks:
        link = links.get(task["id"])
        if link is None:
            continue
        todo = session.get(Todo, link.todo_id)
        if todo is None:
            continue
        body = google_body(task)
        google_done = body["status"] == "completed"
        if link.google_done is None:
            # No known state to compare with, so adopt nothing; the push settles it.
            link.google_done = google_done
            continue
        if google_done == link.google_done:
            continue
        if (todo.done_at is not None) == link.google_done:
            # Google's body, not this to-do's, so an edit made here still pushes.
            todo.done_at = completed_at(task, now) if google_done else None
            adopted += 1
        link.google_done = google_done
        link.content_hash = content_hash(body)
    return adopted


def _create(
    session: Session,
    tasks: list[dict],
    links: dict[str, GoogleTaskLink],
    now: datetime,
) -> int:
    created = 0
    for task in tasks:
        if task["id"] in links:
            continue
        fields = todo_fields(task, now)
        if fields is None:
            continue
        todo = Todo(**fields, source=TodoSource.MANUAL, priority=TodoPriority.MEDIUM)
        session.add(todo)
        session.flush()
        link = GoogleTaskLink(
            todo_id=todo.id,
            google_task_id=task["id"],
            content_hash=content_hash(task_body(todo)),
            google_done=task.get("status") == "completed",
        )
        session.add(link)
        links[task["id"]] = link
        created += 1
    return created
