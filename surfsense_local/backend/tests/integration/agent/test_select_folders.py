"""The agent finds folders by name and ticks them, as the person ticks a folder."""

import pytest
from sqlalchemy import Engine

from modules.folders.models import Folder, FolderState
from modules.source_scope.schemas import SourceScope
from shared.db import create_session_factory
from tests.integration.agent.test_select_sources_add import folder_holding
from tests.integration.agent.test_tool_endpoint import ingest
from tests.integration.agent.test_ui_actions import (
    start_run,
    stored_ticks,
    ui_actions,
)
from tests.integration.agent.tool_endpoint_client import ToolEndpoint
from tests.integration.worker.conftest import stub_model  # noqa: F401

pytestmark = pytest.mark.integration


def trash(engine: Engine, folder_id: int) -> None:
    """The folder moved to the trash."""
    with create_session_factory(engine)() as session:
        session.get(Folder, folder_id).state = FolderState.TRASHED
        session.commit()


async def test_find_sources_finds_a_folder_by_name_with_its_size(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """A folder is listed by its number and name, and how many sources it holds."""
    workspace_id = await tools.workspace()
    inside, _ = ingest(engine, workspace_id, "Plan", "We ship on Friday.")
    folder = folder_holding(engine, workspace_id, inside)
    thread = tools.thread(workspace_id)

    text, is_error = await tools.call(
        workspace_id, "find_sources", {"query": "research"}, thread=thread
    )

    assert is_error is False, text
    assert f"folder {folder}: Research (1 source)" in text
    assert "Plan" not in text


async def test_find_sources_lists_folders_and_files_together(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """One query matches both, so the agent need not guess which it is looking for."""
    workspace_id = await tools.workspace()
    inside, _ = ingest(engine, workspace_id, "Plan", "We ship on Friday.")
    folder = folder_holding(engine, workspace_id, inside)
    note, _ = ingest(engine, workspace_id, "Research ideas", "Cells divide.")
    thread = tools.thread(workspace_id)

    text, _ = await tools.call(
        workspace_id, "find_sources", {"query": "research"}, thread=thread
    )

    assert f"folder {folder}: Research" in text
    assert f"{note}: Research ideas" in text


async def test_find_sources_skips_a_trashed_folder(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """A folder in the trash is not offered."""
    workspace_id = await tools.workspace()
    inside, _ = ingest(engine, workspace_id, "Plan", "We ship on Friday.")
    folder = folder_holding(engine, workspace_id, inside)
    trash(engine, folder)
    thread = tools.thread(workspace_id)

    text, _ = await tools.call(
        workspace_id, "find_sources", {"query": "research"}, thread=thread
    )

    assert f"folder {folder}" not in text
    assert text.startswith("No source")


async def test_select_sources_ticks_a_folder_as_a_folder(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """The stored tick is the folder, which keeps following its files, and the page is told."""
    workspace_id = await tools.workspace()
    inside, _ = ingest(engine, workspace_id, "Plan", "We ship on Friday.")
    folder = folder_holding(engine, workspace_id, inside)
    thread = tools.thread(workspace_id)
    run = start_run(tools, thread)

    text, is_error = await tools.call(
        workspace_id, "select_sources", {"folder_ids": [folder]}, thread=thread
    )

    assert is_error is False, text
    stored = stored_ticks(tools, thread)
    assert stored.folder_ids == [folder]
    assert stored.document_ids == []
    assert await ui_actions(run) == [
        {
            "type": "ui-action",
            "run": run.token,
            "action": "select_sources",
            "all": False,
            "document_ids": [],
            "folder_ids": [folder],
        }
    ]


async def test_select_sources_replaces_with_folders_and_files_together(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """A folder and a file in one call are both ticked, and the old ticks go."""
    workspace_id = await tools.workspace()
    inside, _ = ingest(engine, workspace_id, "Plan", "We ship on Friday.")
    folder = folder_holding(engine, workspace_id, inside)
    note, _ = ingest(engine, workspace_id, "Lab notes", "Cells divide.")
    old, _ = ingest(engine, workspace_id, "Old", "Gone.")
    thread = tools.thread(workspace_id, SourceScope(document_ids=[old]))

    _, is_error = await tools.call(
        workspace_id,
        "select_sources",
        {"folder_ids": [folder], "document_ids": [note]},
        thread=thread,
    )

    assert is_error is False
    stored = stored_ticks(tools, thread)
    assert stored.folder_ids == [folder]
    assert stored.document_ids == [note]


async def test_adding_a_folder_keeps_the_ticks_and_clears_its_exclusion(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """Add keeps the earlier ticks, and a folder the person had unticked is ticked again."""
    workspace_id = await tools.workspace()
    inside, _ = ingest(engine, workspace_id, "Plan", "We ship on Friday.")
    folder = folder_holding(engine, workspace_id, inside)
    kept, _ = ingest(engine, workspace_id, "Lab notes", "Cells divide.")
    thread = tools.thread(
        workspace_id,
        SourceScope(document_ids=[kept], excluded_folder_ids=[folder]),
    )
    run = start_run(tools, thread)

    text, is_error = await tools.call(
        workspace_id,
        "select_sources",
        {"folder_ids": [folder], "add": True},
        thread=thread,
    )

    assert is_error is False, text
    assert text.startswith("Added 1 folder")
    stored = stored_ticks(tools, thread)
    assert stored.folder_ids == [folder]
    assert stored.excluded_folder_ids == []
    assert stored.document_ids == [kept]
    assert (await ui_actions(run))[0]["folder_ids"] == [folder]


async def test_select_sources_refuses_a_trashed_or_foreign_folder(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """A folder that cannot be read is refused by number, and nothing changes."""
    workspace_id = await tools.workspace()
    inside, _ = ingest(engine, workspace_id, "Plan", "We ship on Friday.")
    folder = folder_holding(engine, workspace_id, inside)
    trash(engine, folder)
    kept, _ = ingest(engine, workspace_id, "Lab notes", "Cells divide.")
    thread = tools.thread(workspace_id, SourceScope(document_ids=[kept]))
    run = start_run(tools, thread)

    text, is_error = await tools.call(
        workspace_id,
        "select_sources",
        {"folder_ids": [folder, 999999]},
        thread=thread,
    )

    assert is_error is True
    assert str(folder) in text and "999999" in text
    assert stored_ticks(tools, thread).document_ids == [kept]
    assert await ui_actions(run) == []


async def test_select_sources_still_needs_something_to_select(
    tools: ToolEndpoint,
    stub_model: object,  # noqa: F811
) -> None:
    """Neither list, nor all, is still refused."""
    workspace_id = await tools.workspace()
    thread = tools.thread(workspace_id)

    _, is_error = await tools.call(
        workspace_id, "select_sources", {"add": True}, thread=thread
    )

    assert is_error is True
