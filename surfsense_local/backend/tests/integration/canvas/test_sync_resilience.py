import threading

import pytest
from httpx import AsyncClient

from modules.documents import storage
from tests.integration.canvas.conftest import CanvasSite, ModuleData
from tests.integration.canvas.test_sync_files import (
    PDF,
    documents,
    downloads,
    start,
    sync,
)

pytestmark = pytest.mark.integration


async def test_a_module_item_canvas_no_longer_has_is_skipped_not_fatal(
    client: AsyncClient, canvas_site: CanvasSite
) -> None:
    """A deleted file or page still listed in a module must not stop the class."""
    course = await start(client, canvas_site)
    data = canvas_site.course(course)
    data.files = {55: ("Week1.pdf", PDF)}
    data.modules = [
        ModuleData(
            5,
            "Module A",
            items=[
                {"type": "File", "title": "Gone.pdf", "content_id": 99},
                {"type": "Page", "title": "Gone", "page_url": "gone"},
                {"type": "File", "title": "Week1.pdf", "content_id": 55},
            ],
        )
    ]

    ws = await sync(client)

    assert "Week1.pdf" in await documents(client, ws)


async def test_a_file_over_the_upload_limit_is_not_fetched_and_the_sync_goes_on(
    client: AsyncClient, canvas_site: CanvasSite, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One lecture video must not cost the student the rest of the class."""
    monkeypatch.setattr(storage, "MAX_UPLOAD_BYTES", len(PDF) + 1)
    course = await start(client, canvas_site)
    data = canvas_site.course(course)
    data.files = {55: ("Big.pdf", PDF + b"x" * 10), 56: ("Small.pdf", PDF)}
    data.modules = [ModuleData(5, "Module A", files=[55, 56])]

    ws = await sync(client)

    assert downloads(canvas_site) == ["/download/56"]
    kept = await documents(client, ws)
    assert "Small.pdf" in kept
    assert "Big.pdf" not in kept


async def test_a_sync_started_while_another_runs_is_refused(
    client: AsyncClient, canvas_site: CanvasSite
) -> None:
    """Two runs at once would share one log and race to write the same course."""
    await start(client, canvas_site)
    busy: threading.Lock = client._transport.app.state.canvas_busy  # type: ignore[attr-defined]
    busy.acquire()
    try:
        refused = await client.post("/canvas/sync", json={})
        checked = await client.get("/canvas/stale")
    finally:
        busy.release()

    assert refused.status_code == 409
    assert refused.json()["detail"]["code"] == "canvas_busy"
    assert checked.status_code == 409
