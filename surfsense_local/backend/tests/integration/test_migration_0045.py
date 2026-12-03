"""Revision 0045: a link remembers whether Google had its task done at the last sync."""

from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import Engine, text

from alembic import command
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


def _link(connection, todo_id: int) -> None:
    connection.execute(
        text(
            "INSERT INTO google_task_links(todo_id, google_task_id, content_hash) "
            "VALUES (:id, :task, 'h')"
        ),
        {"id": todo_id, "task": f"g{todo_id}"},
    )


def test_a_link_is_backfilled_from_its_to_dos_done_state(tmp_path: Path) -> None:
    engine = _at_0044(tmp_path)
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO todos(id, title, done_at) VALUES (1, 'Done', '2026-12-01 10:00:00')")
        )
        connection.execute(text("INSERT INTO todos(id, title) VALUES (2, 'Open')"))
        _link(connection, 1)
        _link(connection, 2)

    command.upgrade(_config(engine), "0045")

    with engine.connect() as connection:
        rows = dict(
            connection.execute(
                text("SELECT todo_id, google_done FROM google_task_links")
            ).all()
        )
    assert rows == {1: 1, 2: 0}


def test_a_link_whose_to_do_is_gone_is_left_null(tmp_path: Path) -> None:
    engine = _at_0044(tmp_path)
    with engine.begin() as connection:
        _link(connection, 999)

    command.upgrade(_config(engine), "0045")

    with engine.connect() as connection:
        value = connection.execute(
            text("SELECT google_done FROM google_task_links")
        ).scalar()
    assert value is None


def test_downgrade_keeps_the_links(tmp_path: Path) -> None:
    engine = _at_0044(tmp_path)
    with engine.begin() as connection:
        _link(connection, 1)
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
