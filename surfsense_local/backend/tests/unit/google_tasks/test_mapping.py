from datetime import datetime

from modules.google_tasks.mapping import content_hash, due_date, notes, task_body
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
