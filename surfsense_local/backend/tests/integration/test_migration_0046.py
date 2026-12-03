"""Revision 0046: a to-do's id is never handed out again once the to-do is deleted."""

from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError

from alembic import command
from shared.db import create_db_engine

pytestmark = pytest.mark.integration


def _config(engine: Engine) -> Config:
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parents[2] / "alembic"))
    config.attributes["engine"] = engine
    return config


def _at_0045(tmp_path: Path) -> Engine:
    engine = create_db_engine(tmp_path / "surfsense.db")
    command.upgrade(_config(engine), "0045")
    return engine


def _new_to_do(engine: Engine, title: str = "new") -> int:
    with engine.begin() as connection:
        return connection.execute(
            text("INSERT INTO todos(title) VALUES (:title)"), {"title": title}
        ).lastrowid


def test_a_deleted_to_dos_id_is_not_handed_out_again(tmp_path: Path) -> None:
    engine = _at_0045(tmp_path)
    with engine.begin() as connection:
        for todo_id in (1, 2, 3):
            connection.execute(
                text("INSERT INTO todos(id, title) VALUES (:id, 't')"), {"id": todo_id}
            )
    command.upgrade(_config(engine), "0046")

    first = _new_to_do(engine)
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM todos WHERE id = :id"), {"id": first})
    second = _new_to_do(engine)

    assert first == 4
    assert second == 5


def test_an_id_a_link_still_names_is_not_handed_out_either(tmp_path: Path) -> None:
    """A to-do deleted long ago leaves a link; its id must not come back."""
    engine = _at_0045(tmp_path)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO todos(id, title) VALUES (1, 't')"))
        connection.execute(
            text(
                "INSERT INTO google_task_links(todo_id, google_task_id, content_hash) "
                "VALUES (5, 'g5', 'h')"
            )
        )

    command.upgrade(_config(engine), "0046")

    assert _new_to_do(engine) == 6


def test_an_empty_list_starts_at_one(tmp_path: Path) -> None:
    engine = _at_0045(tmp_path)
    command.upgrade(_config(engine), "0046")

    assert _new_to_do(engine) == 1


def test_every_row_and_column_survives(tmp_path: Path) -> None:
    engine = _at_0045(tmp_path)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO todos(id, title, subject, priority, description, due_at, done_at, "
                "source, source_key) VALUES (7, 'Lab', 'Bio/Labs', 'high', 'Goggles', "
                "'2026-12-02 04:59:00', '2026-12-01 10:00:00', 'canvas', 'k1')"
            )
        )
    with engine.connect() as connection:
        before = connection.execute(text("SELECT * FROM todos ORDER BY id")).all()

    command.upgrade(_config(engine), "0046")

    with engine.connect() as connection:
        after = connection.execute(text("SELECT * FROM todos ORDER BY id")).all()
    assert after == before


def test_the_constraints_and_the_index_survive(tmp_path: Path) -> None:
    engine = _at_0045(tmp_path)
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO todos(title, source, source_key) VALUES ('a', 'canvas', 'k1')")
        )

    command.upgrade(_config(engine), "0046")

    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text("INSERT INTO todos(title, source, source_key) VALUES ('b', 'canvas', 'k1')")
        )
    # `priority` has no CHECK to keep: 0042 added it in place, where SQLite skips one.
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(text("INSERT INTO todos(title, source) VALUES ('d', 'other')"))
    with engine.connect() as connection:
        indexes = {
            row[1] for row in connection.execute(text("PRAGMA index_list(todos)"))
        }
        foreign_keys = [
            (row[2], row[3], row[6])
            for row in connection.execute(text("PRAGMA foreign_key_list(todos)"))
        ]
    assert "todos_workspace" in indexes
    assert foreign_keys == [("workspaces", "workspace_id", "CASCADE")]


def test_downgrade_keeps_the_rows_and_drops_the_guarantee(tmp_path: Path) -> None:
    engine = _at_0045(tmp_path)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO todos(id, title) VALUES (1, 't')"))
    command.upgrade(_config(engine), "0046")

    command.downgrade(_config(engine), "0045")

    with engine.connect() as connection:
        count = connection.execute(text("SELECT count(*) FROM todos")).scalar()
        sql = connection.execute(
            text("SELECT sql FROM sqlite_master WHERE name = 'todos'")
        ).scalar()
    assert count == 1
    assert "AUTOINCREMENT" not in sql.upper()
