from datetime import UTC, datetime

import pytest

from modules.google_tasks.mapping import (
    content_hash,
    due_at_from,
    due_date,
    google_body,
    notes,
    task_body,
    todo_fields,
)
from modules.todos.models import Todo, TodoPriority


def test_due_date_is_the_eastern_date_for_a_late_evening_due_time() -> None:
    """Canvas's 11:59 PM Eastern is stored as the next day in UTC."""
    assert due_date(datetime(2026, 12, 2, 4, 59)) == "2026-12-01T00:00:00.000Z"


def test_due_date_follows_daylight_saving() -> None:
    """The same UTC clock time falls on different Eastern dates in winter and summer."""
    assert due_date(datetime(2026, 12, 2, 4, 30)) == "2026-12-01T00:00:00.000Z"
    assert due_date(datetime(2026, 6, 2, 4, 30)) == "2026-06-02T00:00:00.000Z"


def test_due_date_is_none_without_a_due_time() -> None:
    assert due_date(None) is None


def test_notes_has_subject_then_priority_then_description() -> None:
    assert (
        notes("Bio/Labs", TodoPriority.HIGH, "Bring goggles")
        == "Bio/Labs\nhigh priority\n\nBring goggles"
    )


def test_notes_omits_medium_priority() -> None:
    assert notes("Bio/Labs", TodoPriority.MEDIUM, "Bring goggles") == (
        "Bio/Labs\n\nBring goggles"
    )


def test_notes_with_only_a_description_is_just_the_description() -> None:
    assert notes(None, TodoPriority.MEDIUM, "Bring goggles") == "Bring goggles"


def test_notes_is_none_when_all_are_empty() -> None:
    assert notes(None, TodoPriority.MEDIUM, None) is None


def _todo(**fields: object) -> Todo:
    base: dict[str, object] = {
        "title": "Lab 1",
        "priority": TodoPriority.MEDIUM,
        "subject": None,
        "description": None,
        "due_at": None,
        "done_at": None,
    }
    return Todo(**{**base, **fields})


def test_task_body_marks_open_tasks_needs_action() -> None:
    assert task_body(_todo()) == {
        "title": "Lab 1",
        "notes": None,
        "due": None,
        "status": "needsAction",
    }


def test_task_body_marks_done_tasks_completed() -> None:
    assert task_body(_todo(done_at=datetime(2026, 12, 1)))["status"] == "completed"


def test_content_hash_changes_with_any_mapped_field() -> None:
    base = content_hash(task_body(_todo()))
    changed = [
        _todo(title="Lab 2"),
        _todo(description="Bring goggles"),
        _todo(due_at=datetime(2026, 12, 2, 4, 59)),
        _todo(done_at=datetime(2026, 12, 1)),
    ]
    assert all(content_hash(task_body(todo)) != base for todo in changed)


def test_content_hash_ignores_key_order() -> None:
    assert content_hash({"a": 1, "b": 2}) == content_hash({"b": 2, "a": 1})


NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize("day", ["2026-12-01", "2026-06-15", "2026-03-08", "2026-11-01"])
def test_due_at_from_round_trips_to_the_same_date(day: str) -> None:
    """Including the two daylight-saving days of 2026 in New York."""
    due = f"{day}T00:00:00.000Z"
    assert due_date(due_at_from(due)) == due


def test_due_at_from_is_the_end_of_the_eastern_day_as_a_naive_utc_moment() -> None:
    assert due_at_from("2026-12-01T00:00:00.000Z") == datetime(2026, 12, 2, 4, 59)
    assert due_at_from("2026-06-15T00:00:00.000Z") == datetime(2026, 6, 16, 3, 59)


def test_due_at_from_is_none_without_a_due() -> None:
    assert due_at_from(None) is None


def test_google_body_hashes_like_the_task_body_of_the_to_do_google_holds() -> None:
    todo = _todo(title="Lab 1", description="Bring goggles", due_at=datetime(2026, 12, 2, 4, 59))
    held = {
        "id": "T1",
        "title": "Lab 1",
        "notes": "Bring goggles",
        "due": "2026-12-01T00:00:00.000Z",
        "status": "needsAction",
    }

    assert set(google_body(held)) == {"title", "notes", "due", "status"}
    assert content_hash(google_body(held)) == content_hash(task_body(todo))


def test_google_body_has_none_for_absent_notes_and_due() -> None:
    body = google_body({"id": "T1", "title": "Lab 1", "status": "needsAction"})

    assert body == {"title": "Lab 1", "notes": None, "due": None, "status": "needsAction"}


def test_todo_fields_cuts_a_long_title_and_long_notes() -> None:
    fields = todo_fields(
        {"title": "t" * 501, "notes": "n" * 5001, "status": "needsAction"}, NOW
    )

    assert fields is not None
    assert len(fields["title"]) == 500
    assert len(fields["description"]) == 5000


@pytest.mark.parametrize("title", ["", "   ", None])
def test_todo_fields_is_none_for_a_blank_title(title: str | None) -> None:
    assert todo_fields({"title": title, "status": "needsAction"}, NOW) is None


def test_todo_fields_has_no_description_for_empty_or_blank_notes() -> None:
    for notes_value in (None, "", "  \n"):
        fields = todo_fields({"title": "Lab", "notes": notes_value, "status": "needsAction"}, NOW)
        assert fields is not None
        assert fields["description"] is None


def test_todo_fields_takes_done_at_from_completed() -> None:
    fields = todo_fields(
        {"title": "Lab", "status": "completed", "completed": "2026-12-01T10:30:00.000Z"}, NOW
    )

    assert fields is not None
    assert fields["done_at"] == datetime(2026, 12, 1, 10, 30, tzinfo=UTC)


def test_todo_fields_takes_done_at_from_now_without_a_completed_time() -> None:
    fields = todo_fields({"title": "Lab", "status": "completed"}, NOW)

    assert fields is not None
    assert fields["done_at"] == NOW


def test_todo_fields_leaves_an_open_task_not_done() -> None:
    fields = todo_fields(
        {"title": "Lab", "status": "needsAction", "completed": "2026-12-01T10:30:00.000Z"}, NOW
    )

    assert fields is not None
    assert fields["done_at"] is None


def test_todo_fields_carries_the_due_date_and_title() -> None:
    fields = todo_fields(
        {"title": " Lab 1 ", "notes": "Goggles", "due": "2026-12-01T00:00:00.000Z", "status": "needsAction"},
        NOW,
    )

    assert fields == {
        "title": "Lab 1",
        "description": "Goggles",
        "due_at": datetime(2026, 12, 2, 4, 59),
        "done_at": None,
    }
