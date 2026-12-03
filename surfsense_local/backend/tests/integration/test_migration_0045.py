"""Revision 0045: a link remembers whether Google had its task done at the last sync."""

from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import Engine, text

from alembic import command
from modules.google_tasks.mapping import content_hash
from shared.db import create_db_engine

pytestmark = pytest.mark.integration


def _config(engine: Engine) -> Config:
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parents[2] / "alembic"))
    config.attributes["engine"] = engine
    return config


def _at_0044(tmp_path: Path) -> Engine:
    engine = create_db_engine(tmp_path / "surfsense.db")
    command.upgrade(_config(engine), "0044")
    return engine


def _hash_of(status: str, title: str = "Lab") -> str:
    """What the push stored after sending a to-do with this title in this state."""
    return content_hash(
        {"title": title, "notes": None, "due": None, "status": status}
    )


def _link(connection, todo_id: int, hash_: str) -> None:
    connection.execute(
        text(
            "INSERT INTO google_task_links(todo_id, google_task_id, content_hash) "
            "VALUES (:id, :task, :hash)"
        ),
        {"id": todo_id, "task": f"g{todo_id}", "hash": hash_},
    )


def _done(engine: Engine) -> dict[int, int | None]:
    with engine.connect() as connection:
        return dict(
            connection.execute(
                text("SELECT todo_id, google_done FROM google_task_links")
            ).all()
        )


def test_a_link_is_backfilled_from_what_google_last_received(tmp_path: Path) -> None:
    engine = _at_0044(tmp_path)
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO todos(id, title, done_at) VALUES (1, 'Lab', '2026-12-01 10:00:00')")
        )
        connection.execute(text("INSERT INTO todos(id, title) VALUES (2, 'Lab')"))
        _link(connection, 1, _hash_of("completed"))
        _link(connection, 2, _hash_of("needsAction"))

    command.upgrade(_config(engine), "0045")

    assert _done(engine) == {1: 1, 2: 0}


def test_a_tick_made_here_and_not_yet_pushed_is_not_read_as_googles_state(
    tmp_path: Path,
) -> None:
    """The to-do is done now, but Google last received it open: Google's state is open."""
    engine = _at_0044(tmp_path)
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO todos(id, title, done_at) VALUES (1, 'Lab', '2026-12-01 10:00:00')")
        )
        _link(connection, 1, _hash_of("needsAction"))

    command.upgrade(_config(engine), "0045")

    assert _done(engine) == {1: 0}


def test_an_untick_made_here_and_not_yet_pushed_is_not_read_as_googles_state(
    tmp_path: Path,
) -> None:
    engine = _at_0044(tmp_path)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO todos(id, title) VALUES (1, 'Lab')"))
        _link(connection, 1, _hash_of("completed"))

    command.upgrade(_config(engine), "0045")

    assert _done(engine) == {1: 1}


def test_a_link_whose_hash_matches_neither_state_is_left_null(tmp_path: Path) -> None:
    """A title edited here since the last push: nothing says what Google holds."""
    engine = _at_0044(tmp_path)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO todos(id, title) VALUES (1, 'Lab, edited')"))
        _link(connection, 1, _hash_of("needsAction", title="Lab"))

    command.upgrade(_config(engine), "0045")

    assert _done(engine) == {1: None}


def test_a_link_whose_to_do_is_gone_is_left_null(tmp_path: Path) -> None:
    engine = _at_0044(tmp_path)
    with engine.begin() as connection:
        _link(connection, 999, _hash_of("needsAction"))

    command.upgrade(_config(engine), "0045")

    assert _done(engine) == {999: None}


def test_downgrade_keeps_the_links(tmp_path: Path) -> None:
    engine = _at_0044(tmp_path)
    with engine.begin() as connection:
        _link(connection, 1, "h")
    command.upgrade(_config(engine), "0045")

    command.downgrade(_config(engine), "0044")

    with engine.connect() as connection:
        count = connection.execute(text("SELECT count(*) FROM google_task_links")).scalar()
        columns = [
            row[1]
            for row in connection.execute(text("PRAGMA table_info(google_task_links)"))
        ]
    assert count == 1
    assert "google_done" not in columns
