from urllib.parse import parse_qs, urlsplit

import pytest
from httpx import AsyncClient
from sqlalchemy.orm import Session, sessionmaker

from modules.google_tasks import push
from modules.google_tasks.models import GoogleTaskLink, GoogleTasksConnection
from modules.todos.models import Todo
from tests.integration.google_tasks.conftest import FakeGoogle

pytestmark = pytest.mark.integration

Factory = sessionmaker[Session]
CLIENT = {"client_id": "cid", "client_secret": "s3cret-value"}


async def save_client(client: AsyncClient, **fields: str) -> None:
    saved = await client.put("/google-tasks/client", json={**CLIENT, **fields})
    assert saved.status_code == 200


async def sign_in(client: AsyncClient) -> None:
    """Saves the client and completes a sign-in against the fake."""
    await save_client(client)
    started = await client.post("/google-tasks/sign-in")
    state = parse_qs(urlsplit(started.json()["authorization_url"]).query)["state"][0]
    done = await client.get("/google-tasks/callback", params={"state": state, "code": "c"})
    assert done.status_code == 200


async def test_the_status_before_anything_is_saved(gclient: AsyncClient) -> None:
    status = (await gclient.get("/google-tasks/connection")).json()

    assert status["connected"] is False
    assert status["signed_in"] is False
    assert status["redirect_uri"].startswith("http://127.0.0.1:")
    assert status["redirect_uri"].endswith("/google-tasks/callback")


async def test_saving_a_client_is_connected_but_not_signed_in(
    gclient: AsyncClient,
) -> None:
    await save_client(gclient)

    status = (await gclient.get("/google-tasks/connection")).json()
    assert (status["connected"], status["signed_in"]) == (True, False)
    assert status["client_id"] == "cid"


@pytest.mark.usefixtures("hosts_allowed")
async def test_the_status_never_contains_a_secret(
    gclient: AsyncClient, google: FakeGoogle
) -> None:
    await sign_in(gclient)

    body = (await gclient.get("/google-tasks/connection")).text
    assert "s3cret-value" not in body
    assert "new-refresh" not in body
    assert "access" not in body.replace("access_type", "")


@pytest.mark.usefixtures("hosts_allowed")
async def test_a_new_client_id_signs_the_user_out(gclient: AsyncClient) -> None:
    await sign_in(gclient)

    await save_client(gclient, client_id="another")

    status = (await gclient.get("/google-tasks/connection")).json()
    assert (status["client_id"], status["signed_in"]) == ("another", False)


@pytest.mark.usefixtures("hosts_allowed")
async def test_the_same_client_id_with_a_new_secret_keeps_the_sign_in(
    gclient: AsyncClient,
) -> None:
    await sign_in(gclient)

    await save_client(gclient, client_secret="rotated")

    assert (await gclient.get("/google-tasks/connection")).json()["signed_in"] is True


async def test_signing_in_needs_a_saved_client(gclient: AsyncClient) -> None:
    refused = await gclient.post("/google-tasks/sign-in")

    assert refused.status_code == 409
    assert refused.json()["detail"]["code"] == "google_client_missing"


async def test_signing_in_asks_about_google_hosts_first(gclient: AsyncClient) -> None:
    await save_client(gclient)

    refused = await gclient.post("/google-tasks/sign-in")

    assert refused.status_code == 403
    detail = refused.json()["detail"]
    assert detail["code"] == "egress_disabled"
    assert detail["purpose"] == "google_tasks"
    assert detail["hosts"] == [
        "accounts.google.com",
        "oauth2.googleapis.com",
        "tasks.googleapis.com",
    ]


@pytest.mark.usefixtures("hosts_allowed")
async def test_the_callback_finishes_a_sign_in(gclient: AsyncClient) -> None:
    await sign_in(gclient)

    status = (await gclient.get("/google-tasks/connection")).json()
    assert (status["signed_in"], status["auto_push"]) == (True, True)


async def test_the_callback_refuses_an_unknown_state(gclient: AsyncClient) -> None:
    refused = await gclient.get(
        "/google-tasks/callback", params={"state": "nope", "code": "c"}
    )

    assert refused.status_code == 400
    assert "text/html" in refused.headers["content-type"]


@pytest.mark.usefixtures("hosts_allowed")
async def test_the_callback_reports_a_declined_sign_in(gclient: AsyncClient) -> None:
    await save_client(gclient)
    started = await gclient.post("/google-tasks/sign-in")
    state = parse_qs(urlsplit(started.json()["authorization_url"]).query)["state"][0]

    declined = await gclient.get(
        "/google-tasks/callback", params={"state": state, "error": "access_denied"}
    )

    assert declined.status_code == 400
    assert (await gclient.get("/google-tasks/connection")).json()["signed_in"] is False


@pytest.mark.usefixtures("hosts_allowed")
async def test_sync_runs_a_pass_now_even_with_auto_push_off(
    gclient: AsyncClient, factory: Factory, google: FakeGoogle
) -> None:
    await sign_in(gclient)
    off = await gclient.patch("/google-tasks/connection", json={"auto_push": False})
    assert off.json()["auto_push"] is False
    with factory() as session:
        session.add(Todo(title="Lab 1"))
        session.commit()

    pushed = await gclient.post("/google-tasks/sync")

    assert pushed.status_code == 200
    assert pushed.json() == {"pushed": 1, "deleted": 0, "error": None}


async def test_sync_without_a_sign_in_is_a_conflict(gclient: AsyncClient) -> None:
    refused = await gclient.post("/google-tasks/sync")

    assert refused.status_code == 409
    assert refused.json()["detail"]["code"] == "google_not_connected"


@pytest.mark.usefixtures("hosts_allowed")
async def test_sync_while_a_pass_runs_is_a_conflict(gclient: AsyncClient) -> None:
    await sign_in(gclient)

    with push._LOCK:
        refused = await gclient.post("/google-tasks/sync")

    assert refused.status_code == 409
    assert refused.json()["detail"]["code"] == "google_tasks_busy"


@pytest.mark.usefixtures("signed_in")
async def test_sync_asks_about_google_hosts_first(gclient: AsyncClient) -> None:
    refused = await gclient.post("/google-tasks/sync")

    assert refused.status_code == 403
    assert refused.json()["detail"]["purpose"] == "google_tasks"


async def test_changing_auto_push_without_a_connection_is_a_conflict(
    gclient: AsyncClient,
) -> None:
    refused = await gclient.patch("/google-tasks/connection", json={"auto_push": True})

    assert refused.status_code == 409


@pytest.mark.usefixtures("hosts_allowed")
async def test_disconnecting_removes_the_secrets_and_the_links(
    gclient: AsyncClient, factory: Factory
) -> None:
    await sign_in(gclient)
    with factory() as session:
        session.add(GoogleTaskLink(todo_id=1, google_task_id="g", content_hash="h"))
        session.commit()

    gone = await gclient.delete("/google-tasks/connection")

    assert gone.status_code == 204
    with factory() as session:
        assert session.get(GoogleTasksConnection, 1) is None
        assert session.query(GoogleTaskLink).count() == 0
    assert (await gclient.get("/google-tasks/connection")).json()["connected"] is False
