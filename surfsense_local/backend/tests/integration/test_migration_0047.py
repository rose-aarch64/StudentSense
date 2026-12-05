"""Revision 0047: a to-do remembers whether the user set its due date."""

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


def test_existing_to_dos_start_with_a_date_the_user_has_not_set(tmp_path: Path) -> None:
    engine = create_db_engine(tmp_path / "surfsense.db")
    command.upgrade(_config(engine), "0046")
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO todos(title, due_at) VALUES ('Lab', '2026-12-03 17:15:00')")
        )

    command.upgrade(_config(engine), "0047")

    with engine.connect() as connection:
        rows = connection.execute(text("SELECT due_at, due_edited FROM todos")).all()
    assert [tuple(row) for row in rows] == [("2026-12-03 17:15:00", 0)]


def test_downgrade_drops_the_column(tmp_path: Path) -> None:
    engine = create_db_engine(tmp_path / "surfsense.db")
    command.upgrade(_config(engine), "0047")

    command.downgrade(_config(engine), "0046")

    with engine.connect() as connection:
        columns = [row[1] for row in connection.execute(text("PRAGMA table_info(todos)"))]
    assert "due_edited" not in columns
