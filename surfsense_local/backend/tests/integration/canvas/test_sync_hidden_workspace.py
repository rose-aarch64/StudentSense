import pytest
from httpx import AsyncClient

from tests.integration.canvas.conftest import GOOD_TOKEN, CanvasSite

pytestmark = pytest.mark.integration


async def test_a_course_named_today_does_not_adopt_the_hidden_workspace(
    client: AsyncClient, canvas_site: CanvasSite
) -> None:
    """Today's own workspace is named for it, and no class may take it over."""
    hidden = (await client.get("/today/workspace")).json()["id"]
    canvas_site.courses = [{"id": 1, "name": "Today", "term": {"name": "2026/FA"}}]
    await client.put(
        "/canvas/connection", json={"base_url": canvas_site.base, "token": GOOD_TOKEN}
    )

    synced = await client.post("/canvas/sync", json={})

    assert synced.status_code == 200, synced.text
    course_workspace = synced.json()["courses"][0]["workspace_id"]
    assert course_workspace != hidden
    listed = (await client.get("/workspaces")).json()
    assert course_workspace in [w["id"] for w in listed]
