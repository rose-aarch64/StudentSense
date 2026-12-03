import re
from dataclasses import dataclass, field

import httpx
import pytest
from sqlalchemy import Engine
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
    # The 1-based count of Tasks requests from which every one is answered 429.
    rate_limit_from: int | None = None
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
            if not self.token_ok:
                return httpx.Response(400, json={"error": "invalid_grant"})
            return httpx.Response(200, json={"access_token": "access"})
        path = request.url.path.removeprefix("/tasks/v1")
        self.requests.append((request.method, path))
        self._count += 1
        if self.rate_limit_from and self._count >= self.rate_limit_from:
            return httpx.Response(429, json={})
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
