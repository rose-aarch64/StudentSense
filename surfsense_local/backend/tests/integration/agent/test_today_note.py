"""The Today chat's agent is told what it is for; a workspace chat is not."""

import pytest
from sqlalchemy import Engine

from modules.agent.agent_threads.turn_sources import turn_sources
from modules.chat.models import AgentEngineKind, ChatThread
from modules.chat.schemas import MessageCreate
from modules.today.workspace import get_today_workspace
from modules.workspaces.models import Workspace
from shared.db import create_session_factory

pytestmark = pytest.mark.integration


def agent_thread(workspace_id: int) -> ChatThread:
    return ChatThread(
        workspace_id=workspace_id,
        agent_engine=AgentEngineKind.OPENCODE,
        opencode_session_id="ses_1",
    )


def test_the_today_thread_is_told_its_tools_and_never_to_invent(engine: Engine) -> None:
    with create_session_factory(engine)() as session:
        thread = agent_thread(get_today_workspace(session).id)
        session.add(thread)
        session.flush()

        sources = turn_sources(session, thread, MessageCreate(text="what is due?"))

    note = sources.today_note
    assert note is not None
    assert "surfsense_list_open_todos" in note
    assert "surfsense_search_all_sources" in note
    assert "never repeat or quote it" in note


def test_a_workspace_thread_gets_no_today_note(engine: Engine) -> None:
    with create_session_factory(engine)() as session:
        workspace = Workspace(name="Bio")
        session.add(workspace)
        session.flush()
        thread = agent_thread(workspace.id)
        session.add(thread)
        session.flush()

        sources = turn_sources(session, thread, MessageCreate(text="hi"))

    assert sources.today_note is None
