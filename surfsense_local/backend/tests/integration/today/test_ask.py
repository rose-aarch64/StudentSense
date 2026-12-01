import json
from collections.abc import AsyncIterator
from types import SimpleNamespace

import pytest
from httpx import AsyncClient
from sqlalchemy import Engine

from modules.llm.activity import ModelBusyError
from modules.llm.providers.types import Message
from modules.llm.resolution import ModelResolutionError
from modules.today.reply_schema import REPLY_SCHEMA
from tests.integration.agent.test_tool_endpoint import ingest
from tests.integration.worker.conftest import stub_model  # noqa: F401

pytestmark = pytest.mark.integration

NOW = "2026-11-24T09:30:00-05:00"


class Recorder:
    """Stands in for the selected model and keeps what it was sent."""

    def __init__(self) -> None:
        self.sent: list[Message] = []
        self.options: dict[str, object] = {}
        # What the model says, in two pieces as a stream delivers it.
        self.parts: tuple[str, ...] = ("Two things ", "today.")

    async def chat(
        self, model: str, messages: list[Message], **options: object
    ) -> AsyncIterator[str]:
        self.sent = messages
        self.options = options
        for part in self.parts:
            yield part


@pytest.fixture
def model(monkeypatch: pytest.MonkeyPatch) -> Recorder:
    """The route's chat model, replaced by one that records its prompt."""
    recorder = Recorder()
    selection = SimpleNamespace(provider="test", name="m", connection_id=None)
    monkeypatch.setattr(
        "modules.today.router.resolve_generation",
        lambda session: SimpleNamespace(selection=selection, generator=recorder),
    )
    return recorder


async def test_the_model_is_given_the_date_and_every_workspaces_tasks(
    client: AsyncClient, model: Recorder
) -> None:
    """One question, answered from all the classes at once."""
    bio = (await client.post("/workspaces", json={"name": "Bio"})).json()["id"]
    await client.post(
        "/todos",
        json={"title": "Lab 1", "due_at": "2026-11-24T23:00:00Z", "workspace_id": bio},
    )
    await client.post("/todos", json={"title": "Call the bursar"})

    reply = await client.post(
        "/today/ask", json={"text": "what's going on today?", "now": NOW}
    )

    assert reply.status_code == 200
    assert reply.json() == {"text": "Two things today.", "actions": []}
    system = model.sent[0]
    assert system.role == "system"
    assert "Tuesday, November 24, 2026" in system.content
    assert "[Bio] Lab 1" in system.content
    assert "Call the bursar" in system.content
    assert model.sent[-1] == Message("user", "what's going on today?")


async def test_the_model_is_asked_for_the_constrained_reply(
    client: AsyncClient, model: Recorder
) -> None:
    """The reply carries actions, so the model is held to the schema and told the workspaces."""
    await client.post("/workspaces", json={"name": "Biology 101"})

    await client.post("/today/ask", json={"text": "hi", "now": NOW})

    assert model.options["json_schema"] == REPLY_SCHEMA
    assert "Biology 101" in model.sent[0].content


async def test_a_resolved_action_comes_back_with_the_text(
    client: AsyncClient,
    engine: Engine,
    model: Recorder,
    stub_model: object,  # noqa: F811
) -> None:
    """The page gets ids, never the words the model used."""
    bio = (await client.post("/workspaces", json={"name": "Bio"})).json()["id"]
    source, _ = ingest(engine, bio, "Lab notes", "Cells divide.")
    model.parts = (
        json.dumps(
            {
                "text": "Opening it.",
                "actions": [{"action": "open_document", "title": "Lab notes"}],
            }
        ),
    )

    reply = await client.post(
        "/today/ask", json={"text": "open my lab notes", "now": NOW}
    )

    assert reply.json() == {
        "text": "Opening it.",
        "actions": [
            {
                "action": "open_document",
                "workspace_id": bio,
                "workspace_name": "Bio",
                "document_ids": [source],
                "all": False,
                "title": "Lab notes",
            }
        ],
    }


async def test_plain_text_is_shown_as_it_came(
    client: AsyncClient, model: Recorder
) -> None:
    """A model that ignored the schema still answers."""
    reply = await client.post("/today/ask", json={"text": "hi", "now": NOW})

    assert reply.json() == {"text": "Two things today.", "actions": []}


async def test_an_unresolvable_action_is_said_in_the_text(
    client: AsyncClient, model: Recorder
) -> None:
    """The user hears why nothing opened."""
    model.parts = (
        json.dumps(
            {
                "text": "Opening it.",
                "actions": [{"action": "open_document", "title": "zebra"}],
            }
        ),
    )

    reply = await client.post("/today/ask", json={"text": "open zebra", "now": NOW})

    body = reply.json()
    assert body["actions"] == []
    assert body["text"].startswith("Opening it.")
    assert "zebra" in body["text"]


async def test_the_day_route_returns_the_picture(client: AsyncClient) -> None:
    """The page shows the day as text before anything is asked."""
    await client.post("/todos", json={"title": "Call the bursar"})

    reply = await client.get("/today/day", params={"now": NOW})

    assert reply.status_code == 200
    assert "Tuesday, November 24, 2026" in reply.json()["text"]
    assert "Call the bursar" in reply.json()["text"]


async def test_a_finished_task_is_not_part_of_the_day(
    client: AsyncClient, model: Recorder
) -> None:
    """A checked-off task is not something to schedule."""
    done = await client.post("/todos", json={"title": "Already done"})
    await client.patch(f"/todos/{done.json()['id']}", json={"done": True})

    await client.post("/today/ask", json={"text": "plan my day", "now": NOW})

    assert "Already done" not in model.sent[0].content


async def test_the_persona_rides_after_the_rules_and_earlier_turns_are_kept(
    client: AsyncClient, model: Recorder
) -> None:
    """The window remembers its own conversation; the server does not."""
    await client.put("/persona", json={"text": "Call me Rose."})

    await client.post(
        "/today/ask",
        json={
            "text": "and tomorrow?",
            "now": NOW,
            "history": [
                {"role": "user", "text": "what's today?"},
                {"role": "assistant", "text": "Nothing."},
            ],
        },
    )

    assert model.sent[0].content.endswith("Call me Rose.")
    assert [m.role for m in model.sent] == ["system", "user", "assistant", "user"]


async def test_no_chat_model_selected_says_so(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The window cannot answer without a model, and the user is told why."""

    def none_selected(session: object) -> object:
        raise ModelResolutionError("no chat model selected")

    monkeypatch.setattr("modules.today.router.resolve_generation", none_selected)

    reply = await client.post("/today/ask", json={"text": "hi", "now": NOW})

    assert reply.status_code == 409
    assert "no chat model selected" in reply.text


async def test_a_busy_model_is_not_reported_as_no_model(
    client: AsyncClient, model: Recorder, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A model being deleted has been chosen; the page must not tell the user to choose one."""

    async def busy(key: object) -> None:
        raise ModelBusyError("this model is being deleted")

    monkeypatch.setattr("modules.today.router.model_activity.acquire_use", busy)

    reply = await client.post("/today/ask", json={"text": "hi", "now": NOW})

    assert reply.status_code == 503
    assert "being deleted" in reply.text


async def test_a_time_with_no_zone_is_refused(client: AsyncClient) -> None:
    """Without the user's zone, today could be the wrong day."""
    reply = await client.post(
        "/today/ask", json={"text": "hi", "now": "2026-11-24T09:30:00"}
    )

    assert reply.status_code == 422
