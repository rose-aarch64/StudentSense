import pytest
from httpx import AsyncClient
from sqlalchemy import Engine, select

from modules.workspaces.models import Workspace
from modules.workspaces.seed import ensure_default_workspace
from shared.db import create_session_factory

pytestmark = pytest.mark.integration


async def today_id(client: AsyncClient) -> int:
    response = await client.get("/today/workspace")
    assert response.status_code == 200, response.text
    return response.json()["id"]


async def test_the_today_workspace_is_made_once(client: AsyncClient) -> None:
    assert await today_id(client) == await today_id(client)


async def test_the_hidden_workspace_is_not_listed(client: AsyncClient) -> None:
    hidden = await today_id(client)

    listed = await client.get("/workspaces")

    assert hidden not in [w["id"] for w in listed.json()]


def test_a_fresh_install_still_gets_a_first_workspace(engine: Engine) -> None:
    """Only the hidden workspace exists: the person has nowhere to open into."""
    factory = create_session_factory(engine)
    with factory() as session:
        session.add(Workspace(name="Today", hidden=True))
        session.commit()
        ensure_default_workspace(session)
        session.commit()
        visible = session.scalars(
            select(Workspace.name).where(Workspace.hidden.is_(False))
        ).all()

    assert visible == ["My Workspace"]
