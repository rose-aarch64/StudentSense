"""select_sources can add to the selection, keeping everything already ticked."""

import pytest
from sqlalchemy import Engine

from modules.documents.models import Document, DocumentStatus
from modules.folders.ensure_path import ensure_folder_path
from modules.source_roots.managed_root import ensure_managed_root
from modules.source_scope.schemas import SourceScope
from shared.db import create_session_factory
from tests.integration.agent.test_tool_endpoint import ingest
from tests.integration.agent.test_ui_actions import (
    start_run,
    stored_ticks,
    ui_actions,
)
from tests.integration.agent.tool_endpoint_client import ToolEndpoint
from tests.integration.worker.conftest import stub_model  # noqa: F401

pytestmark = pytest.mark.integration


def folder_holding(engine: Engine, workspace_id: int, document_id: int) -> int:
    """A Library folder that now holds the source; its id."""
    with create_session_factory(engine)() as session:
        library = ensure_managed_root(session, workspace_id)
        folder = ensure_folder_path(session, library, ["Research"])
        session.get(Document, document_id).folder_id = folder.id
        session.commit()
        return folder.id


async def add(tools: ToolEndpoint, workspace_id: int, thread: int, *ids: int):
    """An add call's text and whether it was an error."""
    return await tools.call(
        workspace_id,
        "select_sources",
        {"document_ids": list(ids), "add": True},
        thread=thread,
    )


async def test_adding_keeps_a_ticked_folder(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """A folder tick keeps following the folder after a source is added beside it."""
    workspace_id = await tools.workspace()
    inside, _ = ingest(engine, workspace_id, "Plan", "We ship on Friday.")
    folder = folder_holding(engine, workspace_id, inside)
    beside, _ = ingest(engine, workspace_id, "Lecture 9", "Cells divide.")
    thread = tools.thread(workspace_id, SourceScope(folder_ids=[folder]))

    text, is_error = await add(tools, workspace_id, thread, beside)

    assert is_error is False, text
    assert text.startswith("Added 1 source")
    stored = stored_ticks(tools, thread)
    assert stored.folder_ids == [folder]
    assert stored.document_ids == [beside]


async def test_adding_keeps_a_ticked_source_that_is_still_indexing(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """A source that is not ready yet is still the person's tick."""
    workspace_id = await tools.workspace()
    waiting, _ = ingest(engine, workspace_id, "Plan", "We ship on Friday.")
    other, _ = ingest(engine, workspace_id, "Lecture 9", "Cells divide.")
    thread = tools.thread(workspace_id, SourceScope(document_ids=[waiting]))
    with create_session_factory(engine)() as session:
        session.get(Document, waiting).status = DocumentStatus.PENDING
        session.commit()

    _, is_error = await add(tools, workspace_id, thread, other)

    assert is_error is False
    assert stored_ticks(tools, thread).document_ids == [waiting, other]


async def test_adding_a_source_already_ticked_changes_nothing(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """The same number twice is one tick."""
    workspace_id = await tools.workspace()
    only, _ = ingest(engine, workspace_id, "Plan", "We ship on Friday.")
    thread = tools.thread(workspace_id, SourceScope(document_ids=[only]))

    _, is_error = await add(tools, workspace_id, thread, only)

    assert is_error is False
    assert stored_ticks(tools, thread).document_ids == [only]


async def test_adding_brings_back_a_source_the_ticks_left_out(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """Under `all`, a source unticked singly is ticked again by an add."""
    workspace_id = await tools.workspace()
    left_out, _ = ingest(engine, workspace_id, "Plan", "We ship on Friday.")
    thread = tools.thread(
        workspace_id, SourceScope(all=True, excluded_document_ids=[left_out])
    )

    _, is_error = await add(tools, workspace_id, thread, left_out)

    assert is_error is False
    stored = stored_ticks(tools, thread)
    assert stored.all is True
    assert stored.excluded_document_ids == []


async def test_add_sends_a_frame_that_says_so(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """The page adds too, so its next send keeps the person's ticks."""
    workspace_id = await tools.workspace()
    kept, _ = ingest(engine, workspace_id, "Plan", "We ship on Friday.")
    new, _ = ingest(engine, workspace_id, "Lecture 9", "Cells divide.")
    thread = tools.thread(workspace_id, SourceScope(document_ids=[kept]))
    run = start_run(tools, thread)

    await add(tools, workspace_id, thread, new)

    assert await ui_actions(run) == [
        {
            "type": "ui-action",
            "run": run.token,
            "action": "select_sources",
            "all": False,
            "add": True,
            "document_ids": [new],
        }
    ]


@pytest.mark.parametrize(
    "arguments",
    [
        {"add": True, "all": True},
        {"add": True},
        {"add": "yes", "document_ids": [1]},
    ],
)
async def test_a_malformed_add_changes_nothing(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
    arguments: dict,
) -> None:
    """Add with all, with no list, or with a word for true is refused."""
    workspace_id = await tools.workspace()
    kept, _ = ingest(engine, workspace_id, "Plan", "We ship on Friday.")
    thread = tools.thread(workspace_id, SourceScope(document_ids=[kept]))
    run = start_run(tools, thread)

    _, is_error = await tools.call(
        workspace_id, "select_sources", arguments, thread=thread
    )

    assert is_error is True
    assert stored_ticks(tools, thread).document_ids == [kept]
    assert await ui_actions(run) == []
