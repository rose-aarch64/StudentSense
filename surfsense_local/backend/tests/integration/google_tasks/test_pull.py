from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from modules.google_tasks.mapping import content_hash, google_body, task_body
from modules.google_tasks.models import GoogleTaskLink
from modules.google_tasks.pull import PullResult, apply_google
from modules.todos.models import Todo, TodoPriority, TodoSource

pytestmark = pytest.mark.integration

Factory = sessionmaker[Session]
NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)


def make_todo(factory: Factory, title: str = "Lab 1", **fields: object) -> int:
    with factory() as session:
        todo = Todo(title=title, **{"priority": TodoPriority.MEDIUM, **fields})
        session.add(todo)
        session.commit()
        return todo.id


def make_link(
    factory: Factory,
    todo_id: int,
    google_id: str,
    *,
    done: bool | None,
    hash_: str | None = None,
) -> None:
    with factory() as session:
        todo = session.get(Todo, todo_id)
        if hash_ is None:
            hash_ = content_hash(task_body(todo)) if todo else "old"
        session.add(
            GoogleTaskLink(
                todo_id=todo_id,
                google_task_id=google_id,
                content_hash=hash_,
                google_done=done,
            )
        )
        session.commit()


def task(google_id: str, title: str = "Lab 1", status: str = "needsAction", **extra) -> dict:
    return {"id": google_id, "title": title, "status": status, **extra}


def todos(factory: Factory) -> list[Todo]:
    with factory() as session:
        return list(session.scalars(select(Todo).order_by(Todo.id)))


def links(factory: Factory) -> dict[str, GoogleTaskLink]:
    with factory() as session:
        return {l.google_task_id: l for l in session.scalars(select(GoogleTaskLink))}


def naive(moment: datetime | None) -> datetime | None:
    """The database hands a time back without its zone."""
    return moment.replace(tzinfo=None) if moment else None


def test_a_task_made_in_google_becomes_a_linked_to_do(factory: Factory) -> None:
    phone = task(
        "G1", "Phone task", notes="Goggles", due="2026-12-01T00:00:00.000Z"
    )

    result = apply_google(factory, [phone], now=NOW)

    assert result == PullResult(created=1, adopted=0, matched=0)
    (todo,) = todos(factory)
    assert todo.title == "Phone task"
    assert todo.description == "Goggles"
    assert naive(todo.due_at) == datetime(2026, 12, 2, 4, 59)
    assert todo.source is TodoSource.MANUAL
    assert (todo.workspace_id, todo.subject) == (None, None)
    assert todo.priority is TodoPriority.MEDIUM
    assert todo.done_at is None
    link = links(factory)["G1"]
    assert (link.todo_id, link.google_done) == (todo.id, False)
    assert link.content_hash == content_hash(task_body(todo))


def test_a_task_made_in_google_already_done_becomes_a_done_to_do(factory: Factory) -> None:
    done = task("G1", status="completed", completed="2026-12-01T10:30:00.000Z")

    apply_google(factory, [done], now=NOW)

    (todo,) = todos(factory)
    assert naive(todo.done_at) == datetime(2026, 12, 1, 10, 30)
    assert links(factory)["G1"].google_done is True


def test_a_blank_titled_task_is_not_made_into_a_to_do(factory: Factory) -> None:
    result = apply_google(factory, [task("G1", title="   ")], now=NOW)

    assert result == PullResult(created=0, adopted=0, matched=0)
    assert todos(factory) == []
    assert links(factory) == {}


def test_a_long_title_and_long_notes_are_cut_not_refused(factory: Factory) -> None:
    long = task("G1", title="t" * 900, notes="n" * 7000)

    apply_google(factory, [long], now=NOW)

    (todo,) = todos(factory)
    assert (len(todo.title), len(todo.description)) == (500, 5000)


def test_a_phone_tick_marks_the_to_do_done_with_googles_time(factory: Factory) -> None:
    todo_id = make_todo(factory)
    make_link(factory, todo_id, "G1", done=False)
    ticked = task("G1", status="completed", completed="2026-12-02T08:15:00.000Z")

    result = apply_google(factory, [ticked], now=NOW)

    assert result == PullResult(created=0, adopted=1, matched=0)
    (todo,) = todos(factory)
    assert naive(todo.done_at) == datetime(2026, 12, 2, 8, 15)
    assert links(factory)["G1"].google_done is True


def test_a_phone_untick_marks_the_to_do_not_done(factory: Factory) -> None:
    todo_id = make_todo(factory, done_at=datetime(2026, 12, 1, 9, 0))
    make_link(factory, todo_id, "G1", done=True)

    result = apply_google(factory, [task("G1", status="needsAction")], now=NOW)

    assert result.adopted == 1
    (todo,) = todos(factory)
    assert todo.done_at is None
    assert links(factory)["G1"].google_done is False


# What Google held when the pair last agreed: "Lab 1", open, no notes, no date.
SYNCED = content_hash(google_body(task("G1")))


def test_a_phone_edit_of_title_date_and_notes_comes_back(factory: Factory) -> None:
    todo_id = make_todo(
        factory,
        subject="Chem",
        priority=TodoPriority.HIGH,
        description="Bring goggles",
    )
    make_link(factory, todo_id, "G1", done=False)
    edited = task(
        "G1",
        title="Lab 2",
        notes="Chem\nhigh priority\n\nBring goggles and gloves",
        due="2026-12-05T00:00:00.000Z",
    )

    result = apply_google(factory, [edited], now=NOW)

    assert result.adopted == 1
    (todo,) = todos(factory)
    assert (todo.title, todo.description) == ("Lab 2", "Bring goggles and gloves")
    assert (todo.subject, todo.priority) == ("Chem", TodoPriority.HIGH)
    assert naive(todo.due_at) == datetime(2026, 12, 6, 4, 59)
    assert todo.due_edited is True
    assert links(factory)["G1"].content_hash == content_hash(task_body(todo))


def test_a_phone_edit_made_after_the_edit_here_wins(factory: Factory) -> None:
    todo_id = make_todo(
        factory, title="Lab, revised", updated_at=datetime(2026, 12, 1, 9, 0)
    )
    make_link(factory, todo_id, "G1", done=False, hash_=SYNCED)
    phone = task(
        "G1",
        title="Lab phone",
        status="completed",
        completed="2026-12-02T08:15:00.000Z",
        updated="2026-12-02T08:15:00.000Z",
    )

    result = apply_google(factory, [phone], now=NOW)

    assert result.adopted == 1
    (todo,) = todos(factory)
    assert (todo.title, naive(todo.done_at)) == ("Lab phone", datetime(2026, 12, 2, 8, 15))
    assert links(factory)["G1"].content_hash == content_hash(task_body(todo))


def test_an_edit_here_made_after_the_phone_edit_wins_and_is_left_for_the_push(
    factory: Factory,
) -> None:
    todo_id = make_todo(
        factory, title="Lab, revised", updated_at=datetime(2026, 12, 3, 9, 0)
    )
    make_link(factory, todo_id, "G1", done=False, hash_=SYNCED)
    phone = task(
        "G1",
        status="completed",
        completed="2026-12-02T08:15:00.000Z",
        updated="2026-12-02T08:15:00.000Z",
    )

    result = apply_google(factory, [phone], now=NOW)

    assert result.adopted == 0
    (todo,) = todos(factory)
    assert (todo.title, todo.done_at) == ("Lab, revised", None)
    link = links(factory)["G1"]
    assert link.content_hash == content_hash(google_body(phone))
    assert link.content_hash != content_hash(task_body(todo))


def test_a_tick_here_that_google_has_not_seen_is_left_for_the_push(factory: Factory) -> None:
    ticked_here = datetime(2026, 12, 1, 9, 0)
    todo_id = make_todo(factory, done_at=ticked_here)
    make_link(factory, todo_id, "G1", done=False, hash_=SYNCED)

    result = apply_google(factory, [task("G1", status="needsAction")], now=NOW)

    assert result.adopted == 0
    (todo,) = todos(factory)
    assert naive(todo.done_at) == ticked_here


def test_a_task_google_has_not_changed_leaves_the_to_do_alone(factory: Factory) -> None:
    todo_id = make_todo(factory, title="Lab, revised")
    make_link(factory, todo_id, "G1", done=False, hash_=SYNCED)

    result = apply_google(factory, [task("G1")], now=NOW)

    assert result.adopted == 0
    assert todos(factory)[0].title == "Lab, revised"


def test_a_task_whose_link_names_a_deleted_to_do_is_not_made_again(factory: Factory) -> None:
    """Review focus 3: the push deletes it from Google; the read must not revive it."""
    make_link(factory, 999, "G1", done=False)

    result = apply_google(factory, [task("G1")], now=NOW)

    assert result == PullResult(created=0, adopted=0, matched=0)
    assert todos(factory) == []


def test_an_unlinked_task_is_matched_to_an_unlinked_to_do_of_the_same_title_and_date(
    factory: Factory,
) -> None:
    todo_id = make_todo(factory, title="Lab 1")
    google = task("G1", title="Lab 1")

    result = apply_google(factory, [google], now=NOW)

    assert result == PullResult(created=0, adopted=0, matched=1)
    assert len(todos(factory)) == 1
    link = links(factory)["G1"]
    assert (link.todo_id, link.google_done) == (todo_id, False)
    assert link.content_hash == content_hash(google_body(google))


def test_the_same_title_on_another_date_is_not_a_match(factory: Factory) -> None:
    make_todo(factory, title="Lab 1", due_at=datetime(2026, 12, 2, 4, 59))
    other_day = task("G1", title="Lab 1", due="2026-12-05T00:00:00.000Z")

    result = apply_google(factory, [other_day], now=NOW)

    assert result == PullResult(created=1, adopted=0, matched=0)
    assert len(todos(factory)) == 2


def test_a_match_is_one_to_one_lowest_id_first(factory: Factory) -> None:
    first = make_todo(factory, title="Lab 1")
    make_todo(factory, title="Lab 1")

    result = apply_google(factory, [task("G1")], now=NOW)

    assert result.matched == 1
    assert links(factory)["G1"].todo_id == first
    assert len(todos(factory)) == 2


def test_a_matched_pair_that_differs_in_done_state_is_left_for_the_push(
    factory: Factory,
) -> None:
    make_todo(factory, title="Lab 1", done_at=datetime(2026, 12, 1, 9, 0))
    open_in_google = task("G1", title="Lab 1")

    result = apply_google(factory, [open_in_google], now=NOW)

    assert (result.matched, result.adopted) == (1, 0)
    (todo,) = todos(factory)
    assert todo.done_at is not None
    link = links(factory)["G1"]
    assert link.content_hash == content_hash(google_body(open_in_google))
    assert link.content_hash != content_hash(task_body(todo))


def test_a_google_task_missing_from_the_list_changes_nothing(factory: Factory) -> None:
    todo_id = make_todo(factory)
    make_link(factory, todo_id, "G9", done=False, hash_="keep")

    result = apply_google(factory, [], now=NOW)

    assert result == PullResult(created=0, adopted=0, matched=0)
    link = links(factory)["G9"]
    assert (link.google_done, link.content_hash) == (False, "keep")
