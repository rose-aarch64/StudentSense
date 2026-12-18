from datetime import datetime

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from modules.google_tasks import push
from modules.google_tasks.models import GoogleTaskLink, GoogleTasksConnection
from modules.google_tasks.push import push_tasks
from modules.todos.models import Todo
from tests.integration.google_tasks.conftest import FakeGoogle

pytestmark = pytest.mark.integration

Factory = sessionmaker[Session]


def add_todo(factory: Factory, title: str = "Lab 1", **fields: object) -> int:
    with factory() as session:
        todo = Todo(title=title, **fields)
        session.add(todo)
        session.commit()
        return todo.id


def change_todo(factory: Factory, todo_id: int, **fields: object) -> None:
    with factory() as session:
        todo = session.get(Todo, todo_id)
        for name, value in fields.items():
            setattr(todo, name, value)
        session.commit()


def delete_todo(factory: Factory, todo_id: int) -> None:
    with factory() as session:
        session.delete(session.get(Todo, todo_id))
        session.commit()


def links(factory: Factory) -> dict[int, GoogleTaskLink]:
    with factory() as session:
        return {link.todo_id: link for link in session.scalars(select(GoogleTaskLink))}


def connection(factory: Factory) -> GoogleTasksConnection:
    with factory() as session:
        return session.get(GoogleTasksConnection, 1)


def run(factory: Factory, google: FakeGoogle) -> push.PushResult:
    return push_tasks(factory, transport=google.transport())


signed_in_and_allowed = pytest.mark.usefixtures("hosts_allowed", "signed_in")


@signed_in_and_allowed
def test_a_new_todo_is_inserted_and_linked(factory: Factory, google: FakeGoogle) -> None:
    todo_id = add_todo(factory)

    result = run(factory, google)

    assert result == push.PushResult(pushed=1, deleted=0, error=None)
    (list_id,) = google.tasks
    (task,) = google.tasks[list_id].values()
    assert task["title"] == "Lab 1"
    assert links(factory)[todo_id].google_task_id in google.tasks[list_id]


@signed_in_and_allowed
def test_an_unchanged_todo_makes_no_write_request(
    factory: Factory, google: FakeGoogle
) -> None:
    """A pass still reads Google's list, but changes nothing in it."""
    add_todo(factory)
    run(factory, google)
    google.requests.clear()

    result = run(factory, google)

    assert result == push.PushResult(pushed=0, deleted=0, error=None)
    assert google.writes() == []


@signed_in_and_allowed
def test_an_edited_todo_is_patched_and_its_hash_updated(
    factory: Factory, google: FakeGoogle
) -> None:
    todo_id = add_todo(factory)
    run(factory, google)
    before = links(factory)[todo_id].content_hash

    change_todo(factory, todo_id, title="Lab 1, revised")
    result = run(factory, google)

    assert result.pushed == 1
    (list_id,) = google.tasks
    (task,) = google.tasks[list_id].values()
    assert task["title"] == "Lab 1, revised"
    assert links(factory)[todo_id].content_hash != before


@signed_in_and_allowed
def test_a_deleted_todo_deletes_its_google_task_and_drops_the_link(
    factory: Factory, google: FakeGoogle
) -> None:
    todo_id = add_todo(factory)
    run(factory, google)

    delete_todo(factory, todo_id)
    result = run(factory, google)

    assert result.deleted == 1
    (list_id,) = google.tasks
    assert google.tasks[list_id] == {}
    assert links(factory) == {}


@signed_in_and_allowed
def test_a_404_on_that_delete_still_drops_the_link(
    factory: Factory, google: FakeGoogle
) -> None:
    todo_id = add_todo(factory)
    run(factory, google)
    (list_id,) = google.tasks
    google.tasks[list_id].clear()

    delete_todo(factory, todo_id)
    result = run(factory, google)

    assert result.error is None
    assert links(factory) == {}


@signed_in_and_allowed
@pytest.mark.parametrize("answer", [400, 410])
def test_a_400_or_410_on_that_delete_still_drops_the_link(
    factory: Factory, google: FakeGoogle, answer: int
) -> None:
    """Google's answer for a task it already dropped is not documented; any of
    these means it is gone, and a pass must not stop on it every time."""
    todo_id = add_todo(factory)
    run(factory, google)
    delete_todo(factory, todo_id)
    google.delete_answers = answer

    result = run(factory, google)

    assert result.error is None
    assert links(factory) == {}


@signed_in_and_allowed
def test_the_list_is_created_once_and_its_id_stored(
    factory: Factory, google: FakeGoogle
) -> None:
    add_todo(factory)
    run(factory, google)
    run(factory, google)

    creations = [r for r in google.requests if r == ("POST", "/users/@me/lists")]
    assert len(creations) == 1
    assert connection(factory).list_id in google.lists


@signed_in_and_allowed
def test_an_existing_surfsense_list_is_reused(
    factory: Factory, google: FakeGoogle
) -> None:
    google.lists["Lexisting"] = "SurfSense"
    google.tasks["Lexisting"] = {}
    add_todo(factory)

    run(factory, google)

    assert ("POST", "/users/@me/lists") not in google.requests
    assert connection(factory).list_id == "Lexisting"


@signed_in_and_allowed
def test_a_deleted_google_list_is_recreated_and_every_task_pushed_again(
    factory: Factory, google: FakeGoogle
) -> None:
    """Review focus 2: nothing changed locally, yet the next pass must notice."""
    todo_id = add_todo(factory)
    run(factory, google)
    (old_list,) = google.lists
    google.lists.clear()
    google.tasks.clear()

    result = run(factory, google)

    assert result.pushed == 1
    (list_id,) = google.tasks
    (new_task,) = google.tasks[list_id]
    assert links(factory)[todo_id].google_task_id == new_task
    assert connection(factory).list_id == list_id
    assert list_id != old_list


@signed_in_and_allowed
def test_a_404_on_patch_inserts_the_task_again_and_replaces_the_link(
    factory: Factory, google: FakeGoogle
) -> None:
    """Review focus 3: the user deleted just that task in Google."""
    todo_id = add_todo(factory)
    run(factory, google)
    old_task = links(factory)[todo_id].google_task_id
    (list_id,) = google.tasks
    google.tasks[list_id].clear()

    change_todo(factory, todo_id, title="Lab 1, revised")
    result = run(factory, google)

    assert result.error is None
    (new_task,) = google.tasks[list_id]
    assert new_task != old_task
    assert links(factory)[todo_id].google_task_id == new_task


@signed_in_and_allowed
def test_a_task_google_soft_deleted_is_inserted_again(
    factory: Factory, google: FakeGoogle
) -> None:
    """Google keeps a deleted task and answers a patch 200 with `deleted: true`."""
    todo_id = add_todo(factory)
    run(factory, google)
    old_task = links(factory)[todo_id].google_task_id
    google.soft_deleted.add(old_task)

    change_todo(factory, todo_id, title="Lab 1, revised")
    result = run(factory, google)

    assert result.error is None
    new_task = links(factory)[todo_id].google_task_id
    assert new_task != old_task
    (list_id,) = google.tasks
    assert google.tasks[list_id][new_task]["title"] == "Lab 1, revised"


@signed_in_and_allowed
def test_the_tasks_api_being_off_records_google_api_disabled(
    factory: Factory, google: FakeGoogle
) -> None:
    """The likeliest setup mistake must not read as a refused sign-in."""
    add_todo(factory)
    google.api_disabled = True

    result = run(factory, google)

    assert result.error == "google_api_disabled"
    assert connection(factory).push_error == "google_api_disabled"
    assert links(factory) == {}


@signed_in_and_allowed
def test_a_refused_token_records_google_token_refused_and_writes_no_link(
    factory: Factory, google: FakeGoogle
) -> None:
    """Review focus 5: a dead sign-in changes nothing but the recorded reason."""
    add_todo(factory)
    google.token_ok = False

    result = run(factory, google)

    assert result == push.PushResult(pushed=0, deleted=0, error="google_token_refused")
    assert connection(factory).push_error == "google_token_refused"
    assert connection(factory).pushed_at is None
    assert links(factory) == {}
    assert google.tasks == {}


@signed_in_and_allowed
def test_a_failed_pass_logs_the_code_and_what_google_answered(
    factory: Factory, google: FakeGoogle, caplog: pytest.LogCaptureFixture
) -> None:
    add_todo(factory)
    google.rate_limit_from = 1

    with caplog.at_level("WARNING", logger="modules.google_tasks.push"):
        run(factory, google)

    assert "google_rate_limited" in caplog.text
    assert "GoogleRateLimitedError" in caplog.text


@signed_in_and_allowed
def test_a_rate_limit_stops_the_pass_and_the_next_pass_finishes(
    factory: Factory, google: FakeGoogle
) -> None:
    first = add_todo(factory, "One")
    second = add_todo(factory, "Two")
    # Requests: find list, create list, read the list, insert One, then insert Two is the 5th.
    google.rate_limit_from = 5

    result = run(factory, google)

    assert result.error == "google_rate_limited"
    assert connection(factory).push_error == "google_rate_limited"
    assert set(links(factory)) == {first}

    google.rate_limit_from = None
    assert run(factory, google).error is None
    assert set(links(factory)) == {first, second}


@signed_in_and_allowed
def test_a_successful_pass_records_pushed_at_and_clears_the_error(
    factory: Factory, google: FakeGoogle
) -> None:
    with factory() as session:
        session.get(GoogleTasksConnection, 1).push_error = "google_unreachable"
        session.commit()
    add_todo(factory)

    run(factory, google)

    row = connection(factory)
    assert isinstance(row.pushed_at, datetime)
    assert row.push_error is None


def test_a_refused_host_records_egress_disabled_and_makes_no_request(
    factory: Factory, google: FakeGoogle, signed_in: None
) -> None:
    add_todo(factory)

    result = run(factory, google)

    assert result.error == "egress_disabled"
    assert connection(factory).push_error == "egress_disabled"
    assert google.requests == []


@signed_in_and_allowed
def test_a_pass_while_another_runs_returns_google_tasks_busy(
    factory: Factory, google: FakeGoogle
) -> None:
    add_todo(factory)
    with push._LOCK:
        result = run(factory, google)

    assert result.error == "google_tasks_busy"
    assert connection(factory).push_error is None
    assert google.requests == []


def test_without_a_connection_nothing_happens(
    factory: Factory, google: FakeGoogle
) -> None:
    result = run(factory, google)

    assert result.error == "google_not_connected"
    assert google.requests == []


@pytest.mark.usefixtures("hosts_allowed")
def test_a_saved_client_not_yet_signed_in_is_not_connected(
    factory: Factory, google: FakeGoogle
) -> None:
    from shared.secrets import encrypt

    with factory() as session:
        session.add(
            GoogleTasksConnection(
                id=1, client_id="cid", client_secret_ciphertext=encrypt("secret")
            )
        )
        session.commit()

    assert run(factory, google).error == "google_not_connected"
    assert google.requests == []
