"""The tools that change what the person sees: each answers the model and sends the page a frame."""

import asyncio
import json
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import Engine

from modules.chat.models import ChatThread
from modules.chat.runs.run import Run
from modules.documents.models import Document
from modules.folders.ensure_path import ensure_folder_path
from modules.folders.models import FolderState
from modules.source_roots.managed_root import ensure_managed_root
from modules.source_scope.schemas import SourceScope
from modules.source_scope.thread_scope import thread_ticks
from shared.db import create_session_factory
from tests.integration.agent.test_tool_endpoint import ingest
from tests.integration.agent.tool_endpoint_client import ToolEndpoint
from tests.integration.worker.conftest import stub_model  # noqa: F401

pytestmark = pytest.mark.integration


async def _idle(_run: Run) -> AsyncIterator[bytes]:
    await asyncio.Event().wait()
    yield b""


async def _no_end() -> None:
    return None


def start_run(tools: ToolEndpoint, thread_id: int) -> Run:
    """A reply in progress on the thread, as the page would be following it."""
    return tools.app.state.chat_runs.start(thread_id, _idle, _no_end)


async def ui_actions(run: Run) -> list[dict]:
    """The `ui-action` frames the run holds so far."""
    run.finish()
    frames = [frame async for frame in run.follow()]
    return [
        json.loads(frame.split(b"data: ", 1)[1])
        for frame in frames
        if b'"ui-action"' in frame
    ]


def stored_ticks(tools: ToolEndpoint, thread_id: int) -> SourceScope:
    """The ticks the thread has stored now."""
    with tools.sessions() as session:
        thread = session.get(ChatThread, thread_id)
        assert thread is not None
        return thread_ticks(thread)


def trash_folder_holding(engine: Engine, workspace_id: int, document_id: int) -> None:
    """The source moved into a Library folder that is then in the trash."""
    with create_session_factory(engine)() as session:
        library = ensure_managed_root(session, workspace_id)
        folder = ensure_folder_path(session, library, ["Old"])
        session.get(Document, document_id).folder_id = folder.id
        folder.state = FolderState.TRASHED
        session.commit()


async def test_open_document_answers_the_model_and_sends_one_frame(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """The model reads the title, and the page is told which source to open."""
    workspace_id = await tools.workspace()
    document_id, _ = ingest(engine, workspace_id, "Lab notes", "Cells divide.")
    thread = tools.thread(workspace_id)
    run = start_run(tools, thread)

    text, is_error = await tools.call(
        workspace_id, "open_document", {"document_id": document_id}, thread=thread
    )

    assert is_error is False, text
    assert "Lab notes" in text
    assert await ui_actions(run) == [
        {
            "type": "ui-action",
            "run": run.token,
            "action": "open_document",
            "document_id": document_id,
        }
    ]


async def test_open_document_refuses_a_source_of_another_workspace(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """Another workspace's source is refused by its number, and no frame goes out."""
    workspace_id = await tools.workspace()
    other = await tools.workspace()
    elsewhere, _ = ingest(engine, other, "Memo", "Not yours.")
    thread = tools.thread(workspace_id)
    run = start_run(tools, thread)

    text, is_error = await tools.call(
        workspace_id, "open_document", {"document_id": elsewhere}, thread=thread
    )

    assert is_error is True
    assert str(elsewhere) in text
    assert await ui_actions(run) == []


async def test_open_document_refuses_a_source_in_a_trashed_folder(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """A trashed source is gone to the person, so the agent cannot open it."""
    workspace_id = await tools.workspace()
    document_id, _ = ingest(engine, workspace_id, "Old notes", "Cells divide.")
    trash_folder_holding(engine, workspace_id, document_id)
    thread = tools.thread(workspace_id)
    run = start_run(tools, thread)

    text, is_error = await tools.call(
        workspace_id, "open_document", {"document_id": document_id}, thread=thread
    )

    assert is_error is True
    assert str(document_id) in text
    assert await ui_actions(run) == []


async def test_open_document_refuses_the_placeholder_id_zero(
    tools: ToolEndpoint,
    stub_model: object,  # noqa: F811
) -> None:
    """A model that fills every field with 0 opens nothing."""
    workspace_id = await tools.workspace()

    _, is_error = await tools.call(workspace_id, "open_document", {"document_id": 0})

    assert is_error is True


async def test_open_document_with_no_run_still_answers(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """With no reply in progress there is no page to tell, and the call still answers."""
    workspace_id = await tools.workspace()
    document_id, _ = ingest(engine, workspace_id, "Lab notes", "Cells divide.")

    text, is_error = await tools.call(
        workspace_id, "open_document", {"document_id": document_id}
    )

    assert is_error is False, text


async def test_find_sources_finds_an_unticked_source_by_title(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """A source that is not ticked can still be found, with its number."""
    workspace_id = await tools.workspace()
    ticked, _ = ingest(engine, workspace_id, "Plan", "We ship on Friday.")
    unticked, _ = ingest(engine, workspace_id, "Lab notes", "Cells divide.")
    thread = tools.thread(workspace_id, SourceScope(document_ids=[ticked]))

    text, is_error = await tools.call(
        workspace_id, "find_sources", {"query": "lab"}, thread=thread
    )

    assert is_error is False, text
    assert f"{unticked}: Lab notes" in text
    assert "Plan" not in text


async def test_find_sources_is_limited_to_the_workspace(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """Another workspace's titles are never listed."""
    workspace_id = await tools.workspace()
    other = await tools.workspace()
    ingest(engine, other, "Lab notes", "Not yours.")

    text, is_error = await tools.call(workspace_id, "find_sources", {"query": "lab"})

    assert is_error is False, text
    assert "Lab notes" not in text


async def test_find_sources_skips_a_source_in_a_trashed_folder(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """A trashed source is not offered, so the model cannot pick it."""
    workspace_id = await tools.workspace()
    document_id, _ = ingest(engine, workspace_id, "Old notes", "Cells divide.")
    trash_folder_holding(engine, workspace_id, document_id)

    text, _ = await tools.call(workspace_id, "find_sources", {"query": "old"})

    assert "Old notes" not in text


async def test_find_sources_with_no_match_says_so(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """No match is an answer, not an error."""
    workspace_id = await tools.workspace()
    ingest(engine, workspace_id, "Plan", "We ship on Friday.")

    text, is_error = await tools.call(workspace_id, "find_sources", {"query": "zebra"})

    assert is_error is False, text
    assert "No source" in text


async def test_select_sources_stores_the_ticks(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """The thread's stored scope becomes exactly the chosen sources."""
    workspace_id = await tools.workspace()
    first, _ = ingest(engine, workspace_id, "Plan", "We ship on Friday.")
    second, _ = ingest(engine, workspace_id, "Lab notes", "Cells divide.")
    thread = tools.thread(workspace_id, SourceScope(document_ids=[first]))

    text, is_error = await tools.call(
        workspace_id, "select_sources", {"document_ids": [second]}, thread=thread
    )

    assert is_error is False, text
    stored = stored_ticks(tools, thread)
    assert stored.all is False
    assert stored.document_ids == [second]


async def test_select_sources_sends_the_ticks_to_the_page(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """The page is told the ticks, so its next send does not undo them."""
    workspace_id = await tools.workspace()
    only, _ = ingest(engine, workspace_id, "Lab notes", "Cells divide.")
    thread = tools.thread(workspace_id)
    run = start_run(tools, thread)

    await tools.call(
        workspace_id, "select_sources", {"document_ids": [only]}, thread=thread
    )

    assert await ui_actions(run) == [
        {
            "type": "ui-action",
            "run": run.token,
            "action": "select_sources",
            "all": False,
            "document_ids": [only],
        }
    ]


async def test_select_sources_with_an_empty_list_ticks_nothing(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """An explicit empty list means none, and the next search says so."""
    workspace_id = await tools.workspace()
    ingest(engine, workspace_id, "Plan", "We ship on Friday.")
    thread = tools.thread(workspace_id)

    await tools.call(
        workspace_id, "select_sources", {"document_ids": []}, thread=thread
    )
    text, _ = await tools.call(
        workspace_id, "search_sources", {"query": "ship"}, thread=thread
    )

    assert "No sources are selected" in text


async def test_select_sources_can_tick_everything(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """`all` ticks every source."""
    workspace_id = await tools.workspace()
    first, _ = ingest(engine, workspace_id, "Plan", "We ship on Friday.")
    thread = tools.thread(workspace_id, SourceScope(document_ids=[first]))

    text, is_error = await tools.call(
        workspace_id, "select_sources", {"all": True}, thread=thread
    )

    assert is_error is False, text
    assert stored_ticks(tools, thread).all is True


async def test_select_all_ignores_a_placeholder_id_list(
    tools: ToolEndpoint,
    stub_model: object,  # noqa: F811
) -> None:
    """A model that fills every field sends `document_ids: [0]` beside `all`."""
    workspace_id = await tools.workspace()
    thread = tools.thread(workspace_id, SourceScope())

    text, is_error = await tools.call(
        workspace_id,
        "select_sources",
        {"all": True, "document_ids": [0]},
        thread=thread,
    )

    assert is_error is False, text
    assert stored_ticks(tools, thread).all is True


@pytest.mark.parametrize("arguments", [{}, {"all": "true"}, {"all": 1}])
async def test_select_sources_refuses_a_call_that_does_not_say_what_to_tick(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
    arguments: dict,
) -> None:
    """Only an explicit empty list means none: a malformed call changes nothing."""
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


async def test_select_sources_refuses_an_unknown_id_and_changes_nothing(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """One bad number refuses the call by name and leaves the ticks and the page alone."""
    workspace_id = await tools.workspace()
    other = await tools.workspace()
    kept, _ = ingest(engine, workspace_id, "Plan", "We ship on Friday.")
    elsewhere, _ = ingest(engine, other, "Memo", "Not yours.")
    thread = tools.thread(workspace_id, SourceScope(document_ids=[kept]))
    run = start_run(tools, thread)

    text, is_error = await tools.call(
        workspace_id,
        "select_sources",
        {"document_ids": [kept, elsewhere]},
        thread=thread,
    )

    assert is_error is True
    assert str(elsewhere) in text
    assert stored_ticks(tools, thread).document_ids == [kept]
    assert await ui_actions(run) == []


async def test_select_sources_refuses_a_source_in_a_trashed_folder(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """A trashed source resolves to nothing, so ticking it would read 0 sources."""
    workspace_id = await tools.workspace()
    document_id, _ = ingest(engine, workspace_id, "Old notes", "Cells divide.")
    trash_folder_holding(engine, workspace_id, document_id)
    thread = tools.thread(workspace_id)
    run = start_run(tools, thread)

    text, is_error = await tools.call(
        workspace_id, "select_sources", {"document_ids": [document_id]}, thread=thread
    )

    assert is_error is True
    assert str(document_id) in text
    assert await ui_actions(run) == []
