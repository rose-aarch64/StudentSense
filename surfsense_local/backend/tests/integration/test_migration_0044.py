"""Revision 0044: the Google Tasks connection and the links from to-dos to Google tasks."""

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


def _upgraded(tmp_path: Path) -> Engine:
    engine = create_db_engine(tmp_path / "surfsense.db")
    command.upgrade(_config(engine), "0044")
    return engine


def test_the_connection_table_holds_only_row_one(tmp_path: Path) -> None:
    engine = _upgraded(tmp_path)
    insert = (
        "INSERT INTO google_tasks_connection(id, client_id, client_secret_ciphertext) "
        "VALUES (:id, 'client', x'00')"
    )
    with engine.begin() as connection:
        connection.execute(text(insert), {"id": 1})
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(text(insert), {"id": 2})


def test_a_link_may_name_a_to_do_that_no_longer_exists(tmp_path: Path) -> None:
    """The link must outlive its to-do, so the next pass can delete the Google task."""
    engine = _upgraded(tmp_path)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO google_task_links(todo_id, google_task_id, content_hash) "
                "VALUES (999, 'g1', 'h')"
            )
        )
        count = connection.execute(text("SELECT count(*) FROM google_task_links")).scalar()
    assert count == 1


def test_auto_push_starts_off(tmp_path: Path) -> None:
    engine = _upgraded(tmp_path)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO google_tasks_connection(id, client_id, client_secret_ciphertext) "
                "VALUES (1, 'client', x'00')"
            )
        )
        auto_push = connection.execute(
            text("SELECT auto_push FROM google_tasks_connection")
        ).scalar()
    assert auto_push == 0
