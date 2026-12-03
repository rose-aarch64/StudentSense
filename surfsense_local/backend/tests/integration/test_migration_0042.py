"""Revision 0042: a to-do gains a subject, a priority and a description."""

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


def test_an_existing_task_becomes_medium_priority_with_no_subject(
    tmp_path: Path,
) -> None:
    """A task written before the fields existed must still load."""
    engine = create_db_engine(tmp_path / "surfsense.db")
    command.upgrade(_config(engine), "0041")
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO todos(title) VALUES ('Read ch. 4')"))

    command.upgrade(_config(engine), "0042")

    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT subject, priority, description FROM todos")
        ).one()
    assert tuple(row) == (None, "medium", None)
