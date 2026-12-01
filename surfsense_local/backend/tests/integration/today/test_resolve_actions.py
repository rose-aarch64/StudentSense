"""Today's names, as the user said them, become the ids the page acts on."""

import pytest
from httpx import AsyncClient
from sqlalchemy import Engine

from modules.today.reply_schema import ModelAction
from modules.today.resolve_actions import resolve_actions
from shared.db import create_session_factory
from tests.integration.agent.test_tool_endpoint import ingest
from tests.integration.agent.test_ui_actions import trash_folder_holding
from tests.integration.worker.conftest import stub_model  # noqa: F401

pytestmark = pytest.mark.integration


async def workspace(client: AsyncClient, name: str) -> int:
    """A workspace made the way the app makes one."""
    return (await client.post("/workspaces", json={"name": name})).json()["id"]


def resolve(engine: Engine, *actions: ModelAction):
    """The actions resolved in a fresh session."""
    with create_session_factory(engine)() as session:
        return resolve_actions(session, actions)


def open_(title: str, workspace: str | None = None) -> ModelAction:
    """An open_document action, as the model words it."""
    return ModelAction("open_document", workspace, title, (), False)


async def test_a_title_in_a_named_workspace_opens_that_source(
    client: AsyncClient,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """The same title in two workspaces is told apart by the one named."""
    bio = await workspace(client, "Bio")
    history = await workspace(client, "History")
    in_bio, _ = ingest(engine, bio, "Lab notes", "Cells divide.")
    ingest(engine, history, "Lab notes", "Dates.")

    actions, notes = resolve(engine, open_("Lab notes", "Bio"))

    assert notes == []
    assert [(a.action, a.workspace_id, a.document_ids) for a in actions] == [
        ("open_document", bio, [in_bio])
    ]
    assert actions[0].title == "Lab notes"


async def test_a_title_with_no_workspace_is_found_wherever_it_is(
    client: AsyncClient,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """Without a workspace named, the one holding the source is used."""
    await workspace(client, "Bio")
    history = await workspace(client, "History")
    found, _ = ingest(engine, history, "Treaty summary", "Dates.")

    actions, notes = resolve(engine, open_("treaty"))

    assert notes == []
    assert [(a.workspace_id, a.document_ids) for a in actions] == [(history, [found])]


async def test_two_sources_with_the_title_are_not_guessed(
    client: AsyncClient,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """An ambiguous title opens nothing and says what it found."""
    bio = await workspace(client, "Bio")
    history = await workspace(client, "History")
    ingest(engine, bio, "Lab notes", "Cells divide.")
    ingest(engine, history, "Lab notes", "Dates.")

    actions, notes = resolve(engine, open_("Lab notes"))

    assert actions == []
    assert len(notes) == 1
    assert "Lab notes (Bio)" in notes[0]
    assert "Lab notes (History)" in notes[0]


async def test_an_exact_title_beats_longer_ones(
    client: AsyncClient,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """The title Plan means Plan, not Plan B."""
    bio = await workspace(client, "Bio")
    plan, _ = ingest(engine, bio, "Plan", "A.")
    ingest(engine, bio, "Plan B", "B.")

    actions, notes = resolve(engine, open_("plan", "Bio"))

    assert notes == []
    assert actions[0].document_ids == [plan]


async def test_a_missing_source_becomes_a_sentence(
    client: AsyncClient,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """Nothing matched: no action, and the reply says so."""
    bio = await workspace(client, "Bio")
    ingest(engine, bio, "Plan", "A.")

    actions, notes = resolve(engine, open_("zebra"))

    assert actions == []
    assert len(notes) == 1
    assert "zebra" in notes[0]


async def test_a_source_in_a_trashed_folder_is_not_found(
    client: AsyncClient,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """A trashed source is gone to the person, so Today cannot open it."""
    bio = await workspace(client, "Bio")
    old, _ = ingest(engine, bio, "Old notes", "Cells divide.")
    trash_folder_holding(engine, bio, old)

    actions, notes = resolve(engine, open_("old notes", "Bio"))

    assert actions == []
    assert len(notes) == 1


async def test_select_sources_resolves_each_title_and_names_the_workspace(
    client: AsyncClient,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """Every title must be found, or nothing is ticked."""
    bio = await workspace(client, "Bio")
    first, _ = ingest(engine, bio, "Chapter 4", "A.")
    second, _ = ingest(engine, bio, "Lecture 9", "B.")
    ask = ModelAction("select_sources", "Bio", None, ("chapter 4", "lecture 9"), False)
    missing = ModelAction("select_sources", "Bio", None, ("chapter 4", "zebra"), False)

    actions, notes = resolve(engine, ask)
    refused, refused_notes = resolve(engine, missing)

    assert notes == []
    assert [(a.workspace_id, a.document_ids) for a in actions] == [
        (bio, [first, second])
    ]
    assert refused == []
    assert len(refused_notes) == 1
    assert "zebra" in refused_notes[0]


async def test_select_all_needs_only_a_workspace(
    client: AsyncClient,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """`all` ticks every source of the workspace named."""
    bio = await workspace(client, "Bio")

    actions, notes = resolve(
        engine, ModelAction("select_sources", "bio", None, (), True)
    )

    assert notes == []
    assert [(a.workspace_id, a.all) for a in actions] == [(bio, True)]


async def test_a_workspace_name_matching_two_workspaces_is_ambiguous(
    client: AsyncClient,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """Bio is not guessed between Biology 101 and Biochem, but Biochem is Biochem."""
    await workspace(client, "Biology 101")
    chem = await workspace(client, "Biochem")

    vague, notes = resolve(
        engine, ModelAction("switch_workspace", "Bio", None, (), False)
    )
    exact, exact_notes = resolve(
        engine, ModelAction("switch_workspace", "Biochem", None, (), False)
    )

    assert vague == []
    assert "Biology 101" in notes[0]
    assert "Biochem" in notes[0]
    assert exact_notes == []
    assert [(a.action, a.workspace_id) for a in exact] == [("switch_workspace", chem)]


async def test_a_blank_name_matches_nothing(
    client: AsyncClient,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """Spaces are not a name: they would match every source, and the only workspace."""
    bio = await workspace(client, "Bio")
    ingest(engine, bio, "Plan", "A.")

    opened, open_notes = resolve(engine, open_("   "))
    switched, switch_notes = resolve(
        engine, ModelAction("switch_workspace", "   ", None, (), False)
    )

    assert opened == [] and switched == []
    assert open_notes == [] and switch_notes == []


async def test_a_switch_with_no_workspace_is_dropped(
    client: AsyncClient,
    engine: Engine,
    stub_model: object,  # noqa: F811
) -> None:
    """There is nowhere to go, and no reason to say so."""
    await workspace(client, "Bio")

    actions, notes = resolve(
        engine, ModelAction("switch_workspace", None, None, (), False)
    )

    assert actions == []
    assert notes == []
