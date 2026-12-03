"""Today's chat reaches the sources of every workspace; no other chat does."""

import pytest
from httpx import AsyncClient
from sqlalchemy import Engine

from tests.integration.agent.test_tool_endpoint import ingest
from tests.integration.agent.tool_endpoint_client import ToolEndpoint

pytestmark = pytest.mark.integration

MITOSIS = "Mitosis divides a cell in two: the chromosomes line up, then separate."
OFFICE_HOURS = "Office hours are Tuesday 2 to 4 pm in room 214; write to prof@example.edu."


async def named_workspace(client: AsyncClient, name: str) -> int:
    reply = await client.post("/workspaces", json={"name": name})
    return reply.json()["id"]


async def today_thread(tools: ToolEndpoint) -> tuple[int, int]:
    """The hidden workspace's id, and an agent thread in it."""
    hidden = (await tools.client.get("/today/workspace")).json()["id"]
    return hidden, tools.thread(hidden)


async def test_it_finds_a_passage_in_each_workspace_and_names_it(
    tools: ToolEndpoint, engine: Engine, real_model: object
) -> None:
    bio = await named_workspace(tools.client, "Bio")
    history = await named_workspace(tools.client, "History")
    ingest(engine, bio, "Lecture 9", MITOSIS)
    ingest(engine, history, "Syllabus", OFFICE_HOURS)
    hidden, thread = await today_thread(tools)

    text, is_error = await tools.call(
        hidden, "search_all_sources", {"query": "when are office hours"}, thread=thread
    )

    assert is_error is False, text
    assert 'workspace="Bio"' in text
    assert 'workspace="History"' in text
    assert "room 214" in text


async def test_it_shows_at_most_five_passages(
    tools: ToolEndpoint, engine: Engine, real_model: object
) -> None:
    bio = await named_workspace(tools.client, "Bio")
    history = await named_workspace(tools.client, "History")
    for number in range(4):
        ingest(engine, bio, f"Bio note {number}", f"{MITOSIS} Note {number}.")
        ingest(engine, history, f"History note {number}", f"{OFFICE_HOURS} {number}.")
    hidden, thread = await today_thread(tools)

    text, _ = await tools.call(
        hidden, "search_all_sources", {"query": "office hours"}, thread=thread
    )

    assert text.count("<source id=") == 5


async def test_a_normal_workspace_thread_cannot_search_every_workspace(
    tools: ToolEndpoint, real_model: object
) -> None:
    workspace = await tools.workspace()
    thread = tools.thread(workspace)

    text, is_error = await tools.call(
        workspace, "search_all_sources", {"query": "office hours"}, thread=thread
    )
    listing = await tools.request(workspace, "tools/list", thread=thread)

    assert is_error is True
    assert "Today" in text
    names = [tool["name"] for tool in listing["result"]["tools"]]
    assert "search_all_sources" not in names
    assert "read_any_source" not in names


async def test_the_today_thread_is_offered_both_tools(
    tools: ToolEndpoint, real_model: object
) -> None:
    hidden, thread = await today_thread(tools)

    listing = await tools.request(hidden, "tools/list", thread=thread)

    names = [tool["name"] for tool in listing["result"]["tools"]]
    assert "search_all_sources" in names
    assert "read_any_source" in names


async def test_it_reads_a_source_from_another_workspace(
    tools: ToolEndpoint, engine: Engine, real_model: object
) -> None:
    bio = await named_workspace(tools.client, "Bio")
    document, _ = ingest(engine, bio, "Lecture 9", MITOSIS)
    hidden, thread = await today_thread(tools)

    text, is_error = await tools.call(
        hidden, "read_any_source", {"document_id": document}, thread=thread
    )

    assert is_error is False, text
    assert 'workspace="Bio"' in text
    assert "chromosomes" in text


async def test_it_says_a_source_is_gone(
    tools: ToolEndpoint, real_model: object
) -> None:
    hidden, thread = await today_thread(tools)

    text, is_error = await tools.call(
        hidden, "read_any_source", {"document_id": 99999}, thread=thread
    )

    assert is_error is True
    assert "99999" in text
