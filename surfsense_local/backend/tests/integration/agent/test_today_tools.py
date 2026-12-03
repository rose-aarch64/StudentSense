"""Today's chat reads the open to-dos and takes the person to a workspace."""

import pytest
from sqlalchemy import Engine

from tests.integration.agent.test_search_all_sources import named_workspace, today_thread
from tests.integration.agent.test_tool_endpoint import ingest
from tests.integration.agent.test_ui_actions import start_run, ui_actions
from tests.integration.agent.tool_endpoint_client import ToolEndpoint
from tests.integration.worker.conftest import stub_model  # noqa: F401

pytestmark = pytest.mark.integration


async def test_list_open_todos_gives_the_day_with_subject_and_priority(
    tools: ToolEndpoint,
) -> None:
    await tools.client.post(
        "/todos",
        json={"title": "Lab report", "subject": "Bio/Labs", "priority": "high"},
    )
    await tools.client.post("/todos", json={"title": "Read ch. 4"})
    hidden, thread = await today_thread(tools)

    text, is_error = await tools.call(hidden, "list_open_todos", {}, thread=thread)

    assert is_error is False, text
    assert "Lab report" in text
    assert "Bio/Labs" in text
    assert "high priority" in text
    assert "Read ch. 4" in text


async def test_a_normal_thread_cannot_list_the_todos_or_move_the_page(
    tools: ToolEndpoint,
) -> None:
    workspace = await tools.workspace()
    thread = tools.thread(workspace)

    listed, listed_error = await tools.call(
        workspace, "list_open_todos", {}, thread=thread
    )
    moved, moved_error = await tools.call(
        workspace, "go_to_workspace", {"workspace": "Research"}, thread=thread
    )

    assert listed_error is True and moved_error is True
    assert "Today" in listed and "Today" in moved


async def test_go_to_workspace_sends_the_page_to_the_named_workspace(
    tools: ToolEndpoint,
    stub_model: object,  # noqa: F811
) -> None:
    bio = await named_workspace(tools.client, "Bio")
    hidden, thread = await today_thread(tools)
    run = start_run(tools, thread)

    text, is_error = await tools.call(
        hidden, "go_to_workspace", {"workspace": "bio"}, thread=thread
    )

    assert is_error is False, text
    assert await ui_actions(run) == [
        {
            "type": "ui-action",
            "run": run.token,
            "action": "go_to_workspace",
            "steps": [
                {
                    "action": "switch_workspace",
                    "workspace_id": bio,
                    "workspace_name": "Bio",
                    "document_ids": [],
                    "all": False,
                    "title": None,
                }
            ],
        }
    ]


async def test_go_to_workspace_can_select_and_open_sources_there(
    tools: ToolEndpoint,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    bio = await named_workspace(tools.client, "Bio")
    document, _ = ingest(engine, bio, "Lecture 9", "Cells divide.")
    hidden, thread = await today_thread(tools)
    run = start_run(tools, thread)

    _, is_error = await tools.call(
        hidden,
        "go_to_workspace",
        {"workspace": "Bio", "titles": ["Lecture 9"], "open": "Lecture 9"},
        thread=thread,
    )

    assert is_error is False
    (frame,) = await ui_actions(run)
    assert frame["action"] == "go_to_workspace"
    acted = [(step["action"], step["document_ids"]) for step in frame["steps"]]
    assert acted == [
        ("switch_workspace", []),
        ("select_sources", [document]),
        ("open_document", [document]),
    ]


async def test_go_to_workspace_names_the_real_workspaces_when_it_finds_none(
    tools: ToolEndpoint,
) -> None:
    await named_workspace(tools.client, "Bio")
    hidden, thread = await today_thread(tools)

    text, is_error = await tools.call(
        hidden, "go_to_workspace", {"workspace": "Chemistry"}, thread=thread
    )

    assert is_error is True
    assert "Chemistry" in text
    assert "Bio" in text
