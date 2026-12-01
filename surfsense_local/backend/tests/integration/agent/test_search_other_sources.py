"""The agent finds the source that answers what the ticked ones do not."""

import pytest
from sqlalchemy import Engine

from modules.documents.models import DocumentType
from modules.source_scope.schemas import SourceScope
from tests.integration.agent.test_tool_endpoint import ingest
from tests.integration.agent.test_ui_actions import trash_folder_holding
from tests.integration.agent.tool_endpoint_client import ToolEndpoint

pytestmark = pytest.mark.integration

QUESTION = "How does a cell divide?"
MITOSIS = "Mitosis divides a cell in two: the chromosomes line up, then separate."
SHIPPING = "We ship on Friday 14 November, after the security review."


async def search(tools: ToolEndpoint, workspace_id: int, thread: int, query: str):
    """The tool's answer to a query, and whether it was an error."""
    return await tools.call(
        workspace_id, "search_other_sources", {"query": query}, thread=thread
    )


async def test_it_offers_an_unticked_source_that_answers(
    tools: ToolEndpoint, engine: Engine, real_model: object
) -> None:
    """The ticked source says nothing about cells; the unticked one does."""
    workspace_id = await tools.workspace()
    plan, _ = ingest(engine, workspace_id, "Plan", SHIPPING)
    lecture, _ = ingest(engine, workspace_id, "Lecture 9", MITOSIS)
    thread = tools.thread(workspace_id, SourceScope(document_ids=[plan]))

    text, is_error = await search(tools, workspace_id, thread, QUESTION)

    assert is_error is False, text
    assert f"{lecture}: Lecture 9" in text
    assert "chromosomes" in text
    assert "Plan" not in text.split("Selected")[0]


async def test_it_never_offers_a_ticked_source(
    tools: ToolEndpoint, engine: Engine, real_model: object
) -> None:
    """A source already ticked is searched by search_sources, not offered again."""
    workspace_id = await tools.workspace()
    lecture, _ = ingest(engine, workspace_id, "Lecture 9", MITOSIS)
    ingest(engine, workspace_id, "Menu", "Soup, bread and salad.")
    thread = tools.thread(workspace_id, SourceScope(document_ids=[lecture]))

    text, _ = await search(tools, workspace_id, thread, QUESTION)

    assert f"{lecture}: Lecture 9" not in text
    assert "chromosomes" not in text


async def test_it_names_the_current_selection(
    tools: ToolEndpoint, engine: Engine, real_model: object
) -> None:
    """select_sources replaces the selection, so the agent needs the numbers to add to."""
    workspace_id = await tools.workspace()
    plan, _ = ingest(engine, workspace_id, "Plan", SHIPPING)
    ingest(engine, workspace_id, "Lecture 9", MITOSIS)
    thread = tools.thread(workspace_id, SourceScope(document_ids=[plan]))

    text, _ = await search(tools, workspace_id, thread, QUESTION)

    assert f"Selected now: {plan}" in text
    assert "surfsense_select_sources" in text


async def test_it_leaves_out_a_trashed_folders_source(
    tools: ToolEndpoint, engine: Engine, real_model: object
) -> None:
    """A trashed source is gone to the person, so it is not offered."""
    workspace_id = await tools.workspace()
    plan, _ = ingest(engine, workspace_id, "Plan", SHIPPING)
    lecture, _ = ingest(engine, workspace_id, "Lecture 9", MITOSIS)
    trash_folder_holding(engine, workspace_id, lecture)
    thread = tools.thread(workspace_id, SourceScope(document_ids=[plan]))

    text, _ = await search(tools, workspace_id, thread, QUESTION)

    assert f"{lecture}: Lecture 9" not in text


async def test_it_leaves_out_another_workspaces_source(
    tools: ToolEndpoint, engine: Engine, real_model: object
) -> None:
    """Another workspace is someone else's research."""
    workspace_id, elsewhere = await tools.workspace(), await tools.workspace()
    plan, _ = ingest(engine, workspace_id, "Plan", SHIPPING)
    foreign, _ = ingest(engine, elsewhere, "Lecture 9", MITOSIS)
    thread = tools.thread(workspace_id, SourceScope(document_ids=[plan]))

    text, _ = await search(tools, workspace_id, thread, QUESTION)

    assert f"{foreign}: Lecture 9" not in text


async def test_it_does_not_offer_an_artifact(
    tools: ToolEndpoint, engine: Engine, real_model: object
) -> None:
    """An artifact is the agent's own output, not a source to suggest."""
    workspace_id = await tools.workspace()
    plan, _ = ingest(engine, workspace_id, "Plan", SHIPPING)
    summary, _ = ingest(engine, workspace_id, "Summary", MITOSIS, DocumentType.ARTIFACT)
    thread = tools.thread(workspace_id, SourceScope(document_ids=[plan]))

    text, _ = await search(tools, workspace_id, thread, QUESTION)

    assert f"{summary}: Summary" not in text


async def test_it_says_so_when_every_source_is_ticked(
    tools: ToolEndpoint, engine: Engine, real_model: object
) -> None:
    """With nothing left to search the answer is a sentence, not an error."""
    workspace_id = await tools.workspace()
    plan, _ = ingest(engine, workspace_id, "Plan", SHIPPING)
    thread = tools.thread(workspace_id, SourceScope(document_ids=[plan]))

    text, is_error = await search(tools, workspace_id, thread, QUESTION)

    assert is_error is False
    assert "already selected" in text


async def test_it_calls_what_it_returns_the_nearest_not_a_confirmed_answer(
    tools: ToolEndpoint, engine: Engine, real_model: object
) -> None:
    """Search ranks something for any words, so the agent is told to judge by the passage."""
    workspace_id = await tools.workspace()
    plan, _ = ingest(engine, workspace_id, "Plan", SHIPPING)
    ingest(engine, workspace_id, "Menu", "Soup, bread and salad.")
    thread = tools.thread(workspace_id, SourceScope(document_ids=[plan]))

    text, is_error = await search(tools, workspace_id, thread, "zzqxv7")

    assert is_error is False
    assert "not confirmed answers" in text
    assert "only if its passage answers" in text


async def test_it_refuses_a_missing_query(
    tools: ToolEndpoint, engine: Engine, real_model: object
) -> None:
    """A call with no words to look for is an error the model can read."""
    workspace_id = await tools.workspace()
    thread = tools.thread(workspace_id)

    text, is_error = await tools.call(
        workspace_id, "search_other_sources", {}, thread=thread
    )

    assert is_error is True
    assert "query" in text
