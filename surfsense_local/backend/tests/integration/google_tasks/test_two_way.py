from datetime import UTC, datetime

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from modules.google_tasks.models import GoogleTaskLink, GoogleTasksConnection
from modules.todos.models import Todo
from shared.secrets import encrypt
from tests.integration.google_tasks.conftest import FakeGoogle
from tests.integration.google_tasks.test_push import (
    add_todo,
    change_todo,
    delete_todo,
    links,
    run,
    signed_in_and_allowed,
)

pytestmark = pytest.mark.integration

Factory = sessionmaker[Session]


def all_todos(factory: Factory) -> list[Todo]:
    with factory() as session:
        return list(session.scalars(select(Todo).order_by(Todo.id)))


def made_list(factory: Factory, google: FakeGoogle) -> str:
    """Runs one empty pass, which makes the SurfSense list, and returns its id."""
    run(factory, google)
    (list_id,) = google.tasks
    return list_id


@signed_in_and_allowed
def test_a_task_added_on_the_phone_becomes_a_to_do_and_is_not_pushed_back(
    factory: Factory, google: FakeGoogle
) -> None:
    list_id = made_list(factory, google)
    google.add_task(
        list_id, title="Buy milk", notes="Two litres", due="2026-12-01T00:00:00.000Z"
    )
    google.requests.clear()

    result = run(factory, google)

    assert result.error is None
    (todo,) = all_todos(factory)
    assert (todo.title, todo.description) == ("Buy milk", "Two litres")
    assert google.writes() == []


@signed_in_and_allowed
def test_a_phone_tick_is_adopted_and_a_later_edit_here_does_not_untick_it(
    factory: Factory, google: FakeGoogle
) -> None:
    todo_id = add_todo(factory, "Lab")
    run(factory, google)
    task_id = links(factory)[todo_id].google_task_id
    google.set_status(task_id, "completed")

    run(factory, google)

    assert all_todos(factory)[0].done_at is not None
    change_todo(factory, todo_id, title="Lab 2")
    run(factory, google)
    (list_id,) = google.tasks
    assert google.tasks[list_id][task_id]["status"] == "completed"
    assert google.tasks[list_id][task_id]["title"] == "Lab 2"


@signed_in_and_allowed
def test_a_phone_untick_is_adopted(factory: Factory, google: FakeGoogle) -> None:
    from datetime import datetime

    todo_id = add_todo(factory, "Lab")
    run(factory, google)
    change_todo(factory, todo_id, done_at=datetime(2026, 12, 1, 9, 0))
    run(factory, google)
    task_id = links(factory)[todo_id].google_task_id
    (list_id,) = google.tasks
    assert google.tasks[list_id][task_id]["status"] == "completed"
    google.set_status(task_id, "needsAction")

    run(factory, google)

    assert all_todos(factory)[0].done_at is None


@signed_in_and_allowed
def test_an_edit_here_made_after_a_phone_tick_wins_and_unticks_google(
    factory: Factory, google: FakeGoogle
) -> None:
    todo_id = add_todo(factory, "Lab")
    run(factory, google)
    task_id = links(factory)[todo_id].google_task_id
    google.set_status(task_id, "completed", updated="2026-12-02T08:00:00.000Z")
    change_todo(
        factory, todo_id, title="Lab, revised", updated_at=datetime(2026, 12, 2, 9, 0, tzinfo=UTC)
    )

    run(factory, google)

    assert all_todos(factory)[0].done_at is None
    (list_id,) = google.tasks
    assert google.tasks[list_id][task_id]["title"] == "Lab, revised"
    assert google.tasks[list_id][task_id]["status"] == "needsAction"


@signed_in_and_allowed
def test_a_phone_tick_made_after_an_edit_here_wins_and_replaces_the_edit(
    factory: Factory, google: FakeGoogle
) -> None:
    todo_id = add_todo(factory, "Lab")
    run(factory, google)
    task_id = links(factory)[todo_id].google_task_id
    change_todo(
        factory, todo_id, title="Lab, revised", updated_at=datetime(2026, 12, 2, 8, 0, tzinfo=UTC)
    )
    google.set_status(task_id, "completed", updated="2026-12-02T09:00:00.000Z")

    run(factory, google)

    todo = all_todos(factory)[0]
    assert (todo.title, todo.done_at is not None) == ("Lab", True)
    (list_id,) = google.tasks
    assert google.tasks[list_id][task_id]["title"] == "Lab"


@signed_in_and_allowed
def test_disconnecting_and_connecting_again_makes_no_duplicates_in_google_or_here(
    factory: Factory, google: FakeGoogle
) -> None:
    """Review focus 2: the old links are gone, the list and the to-dos are not."""
    add_todo(factory, "One")
    add_todo(factory, "Two")
    run(factory, google)
    (list_id,) = google.tasks
    with factory() as session:
        session.execute(delete(GoogleTaskLink))
        session.execute(delete(GoogleTasksConnection))
        session.add(
            GoogleTasksConnection(
                id=1,
                client_id="cid",
                client_secret_ciphertext=encrypt("secret"),
                refresh_token_ciphertext=encrypt("refresh"),
                auto_push=True,
            )
        )
        session.commit()
    google.requests.clear()

    result = run(factory, google)

    assert result.error is None
    assert len(google.tasks[list_id]) == 2
    assert len(all_todos(factory)) == 2
    assert google.writes() == []
    assert len(links(factory)) == 2


@signed_in_and_allowed
def test_a_task_added_on_the_phone_after_the_newest_to_do_was_deleted_does_not_stall_the_sync(
    factory: Factory, google: FakeGoogle
) -> None:
    """The newest to-do's id used to be handed to the next to-do, onto its old link."""
    add_todo(factory, "Kept")
    newest = add_todo(factory, "Newest")
    run(factory, google)
    delete_todo(factory, newest)
    (list_id,) = google.tasks
    google.add_task(list_id, title="From the phone")

    result = run(factory, google)

    assert result.error is None
    titles = [todo.title for todo in all_todos(factory)]
    assert titles == ["Kept", "From the phone"]
    assert all(todo.id != newest for todo in all_todos(factory))
    assert len(google.tasks[list_id]) == 2


@signed_in_and_allowed
def test_a_tick_on_a_deleted_to_dos_task_does_not_tick_an_unrelated_new_to_do(
    factory: Factory, google: FakeGoogle
) -> None:
    add_todo(factory, "Kept")
    newest = add_todo(factory, "Newest")
    run(factory, google)
    newest_task = links(factory)[newest].google_task_id
    delete_todo(factory, newest)
    google.set_status(newest_task, "completed")
    unrelated = add_todo(factory, "Unrelated")

    result = run(factory, google)

    assert result.error is None
    assert unrelated != newest
    by_title = {todo.title: todo for todo in all_todos(factory)}
    assert by_title["Unrelated"].done_at is None
    (list_id,) = google.tasks
    assert newest_task not in google.tasks[list_id]


@signed_in_and_allowed
def test_a_list_longer_than_one_page_is_read_in_full(
    factory: Factory, google: FakeGoogle
) -> None:
    list_id = made_list(factory, google)
    for number in range(120):
        google.add_task(list_id, title=f"Task {number}")
    google.requests.clear()

    result = run(factory, google)

    assert result.error is None
    assert len(all_todos(factory)) == 120
    reads = [r for r in google.requests if r == ("GET", f"/lists/{list_id}/tasks")]
    assert len(reads) == 2


@signed_in_and_allowed
def test_a_ticked_and_hidden_task_is_still_read(
    factory: Factory, google: FakeGoogle
) -> None:
    list_id = made_list(factory, google)
    task_id = google.add_task(list_id, title="Done on the phone")
    google.set_status(task_id, "completed")

    run(factory, google)

    (todo,) = all_todos(factory)
    assert todo.title == "Done on the phone"
    assert todo.done_at is not None


@signed_in_and_allowed
def test_a_to_do_deleted_here_is_deleted_in_google_and_not_made_again(
    factory: Factory, google: FakeGoogle
) -> None:
    """Review focus 3: the read must not revive what the push is about to delete."""
    todo_id = add_todo(factory, "Gone")
    run(factory, google)
    delete_todo(factory, todo_id)

    result = run(factory, google)

    assert result.error is None
    (list_id,) = google.tasks
    assert google.tasks[list_id] == {}
    assert all_todos(factory) == []
