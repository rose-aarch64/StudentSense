import re
from collections.abc import AsyncGenerator
from dataclasses import dataclass, field

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import Engine

from api.main import create_app
from sqlalchemy.orm import Session, sessionmaker

from modules.egress.models import EgressDestination
from modules.google_tasks.consent import GOOGLE_HOSTS
from modules.google_tasks.models import GoogleTasksConnection
from shared.db import create_session_factory
from shared.secrets import encrypt

_TASK = re.compile(r"^/lists/(?P<list>[^/]+)/tasks(?:/(?P<task>[^/]+))?$")


@dataclass
class FakeGoogle:
    """Google's token endpoint and Tasks API, as far as a push touches them."""

    lists: dict[str, str] = field(default_factory=dict)
    tasks: dict[str, dict[str, dict]] = field(default_factory=dict)
    # Every request, as (method, path); the token endpoint's path is "token".
    requests: list[tuple[str, str]] = field(default_factory=list)
    token_ok: bool = True
    # The refresh token an authorization code buys; None for a response without one.
    issued_refresh: str | None = "new-refresh"
    # The form of every request to the token endpoint.
    token_forms: list[dict[str, str]] = field(default_factory=list)
    # The 1-based count of Tasks requests from which every one is answered 429.
    rate_limit_from: int | None = None
    # Ids of tasks the user deleted in Google: they stay, and a patch answers 200
    # with `deleted: true`, as Google soft-deletes.
    soft_deleted: set[str] = field(default_factory=set)
    # The Tasks API is not turned on for the user's project: every request is a 403.
    api_disabled: bool = False
    _count: int = 0
    _ids: int = 0

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    def task_requests(self) -> list[tuple[str, str]]:
        return [r for r in self.requests if r[1].startswith("/lists/")]

    def _next_id(self, prefix: str) -> str:
        self._ids += 1
        return f"{prefix}{self._ids}"

    def _handle(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "oauth2.googleapis.com":
            self.requests.append((request.method, "token"))
            form = dict(httpx.QueryParams(request.content.decode()))
            self.token_forms.append(form)
            if not self.token_ok or form.get("code") == "bad-code":
                return httpx.Response(400, json={"error": "invalid_grant"})
            answer = {"access_token": "access"}
            if form["grant_type"] == "authorization_code" and self.issued_refresh:
                answer["refresh_token"] = self.issued_refresh
            return httpx.Response(200, json=answer)
        path = request.url.path.removeprefix("/tasks/v1")
        self.requests.append((request.method, path))
        self._count += 1
        if self.rate_limit_from and self._count >= self.rate_limit_from:
            return httpx.Response(429, json={})
        if self.api_disabled:
            reason = {"error": {"errors": [{"reason": "accessNotConfigured"}]}}
            return httpx.Response(403, json=reason)
        return self._route(request, path)

    def _route(self, request: httpx.Request, path: str) -> httpx.Response:
        import json

        if path == "/users/@me/lists" and request.method == "GET":
            items = [{"id": i, "title": t} for i, t in self.lists.items()]
            return httpx.Response(200, json={"items": items})
        if path == "/users/@me/lists" and request.method == "POST":
            list_id = self._next_id("L")
            self.lists[list_id] = json.loads(request.content)["title"]
            self.tasks[list_id] = {}
            return httpx.Response(200, json={"id": list_id})
        if path.startswith("/users/@me/lists/") and request.method == "GET":
            found = path.rsplit("/", 1)[1] in self.lists
            return httpx.Response(200 if found else 404, json={})
        match = _TASK.match(path)
        if match is None or match["list"] not in self.lists:
            return httpx.Response(404, json={})
        in_list = self.tasks[match["list"]]
        if request.method == "POST":
            task_id = self._next_id("T")
            in_list[task_id] = json.loads(request.content)
            return httpx.Response(200, json={"id": task_id})
        if match["task"] not in in_list:
            return httpx.Response(404, json={})
        if request.method == "PATCH":
            if match["task"] in self.soft_deleted:
                return httpx.Response(200, json={"id": match["task"], "deleted": True})
            in_list[match["task"]].update(json.loads(request.content))
            return httpx.Response(200, json={"id": match["task"]})
        del in_list[match["task"]]
        return httpx.Response(204)


@pytest.fixture
def google() -> FakeGoogle:
    return FakeGoogle()


@pytest.fixture
def factory(engine: Engine) -> sessionmaker[Session]:
    return create_session_factory(engine)


@pytest.fixture
async def gclient(
    engine: Engine, google: FakeGoogle
) -> AsyncGenerator[AsyncClient, None]:
    """The app over this test's database, with Google replaced by the fake."""
    app = create_app()
    app.state.session_factory = create_session_factory(engine)
    app.state.google_transport = google.transport()
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


@pytest.fixture
def hosts_allowed(factory: sessionmaker[Session]) -> None:
    with factory() as session:
        for url in GOOGLE_HOSTS:
            host = url.removeprefix("https://")
            session.add(EgressDestination(destination=f"host:{host}", enabled=True))
        session.commit()


@pytest.fixture
def signed_in(factory: sessionmaker[Session]) -> None:
    with factory() as session:
        session.add(
            GoogleTasksConnection(
                id=1,
                client_id="cid",
                client_secret_ciphertext=encrypt("secret"),
                refresh_token_ciphertext=encrypt("refresh"),
                auto_push=True,
            )
        )
        session.commit()
