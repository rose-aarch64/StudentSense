from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from modules.google_tasks.mapping import (
    adopt_google,
    content_hash,
    due_date,
    google_body,
    google_updated,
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
    a change made here while Google was being read is a change made here. For a
    task changed on both sides, the later edit wins.
    """
    now = now or datetime.now(UTC)
    with factory() as session:
        # A link counts even when its to-do is gone: the push deletes that
        # Google task, and reading must not make it a to-do again.
        links = {link.google_task_id: link for link in session.scalars(select(GoogleTaskLink))}
        matched = _match(session, tasks, links)
        adopted = _follow_google(session, tasks, links, now)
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


def _follow_google(
    session: Session,
    tasks: list[dict],
    links: dict[str, GoogleTaskLink],
    now: datetime,
) -> int:
    """Adopt what changed in Google, unless this side changed later.

    A task differs from the link's hash when Google changed it. If the to-do still
    matches that hash, Google's edit is adopted. If the to-do changed too, the
    later edit wins whole: Google's `updated` against the to-do's `updated_at`,
    a tie going to this side. The link then keeps the hash of Google's body, so a
    to-do that won still pushes.
    """
    adopted = 0
    for task in tasks:
        link = links.get(task["id"])
        todo = session.get(Todo, link.todo_id) if link else None
        body = google_body(task)
        if todo is None or content_hash(body) == link.content_hash:
            continue
        changed_here = content_hash(task_body(todo)) != link.content_hash
        stamp = google_updated(task)
        if not changed_here or stamp is None or stamp > todo.updated_at:
            adopt_google(todo, task, now)
            adopted += 1
        link.google_done = body["status"] == "completed"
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
