import asyncio
import time
from collections.abc import Callable
from datetime import timedelta

import pytest
from sqlalchemy.orm import Session, sessionmaker

from modules.google_tasks import schedule
from modules.google_tasks.models import GoogleTasksConnection
from modules.google_tasks.schedule import pushing_periodically, push_if_enabled
from modules.todos.models import Todo
from tests.integration.google_tasks.conftest import FakeGoogle

pytestmark = pytest.mark.integration

Factory = sessionmaker[Session]
FAST = timedelta(milliseconds=50)


async def wait_until(condition: Callable[[], bool], seconds: float = 3.0) -> None:
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "the condition never held"
        await asyncio.sleep(0.02)


def set_auto_push(factory: Factory, on: bool) -> None:
    with factory() as session:
        session.get(GoogleTasksConnection, 1).auto_push = on
        session.commit()


def test_the_timer_is_first_after_a_minute_and_then_every_fifteen() -> None:
    assert schedule.FIRST_AFTER == timedelta(minutes=1)
    assert schedule.EVERY == timedelta(minutes=15)


async def test_a_pass_with_no_connection_returns_none(factory: Factory) -> None:
    assert await push_if_enabled(factory) is None


@pytest.mark.usefixtures("hosts_allowed", "signed_in")
async def test_a_pass_with_auto_push_off_asks_google_nothing(
    factory: Factory, google: FakeGoogle
) -> None:
    """The switch is the user's consent to use the sign-in with nobody there."""
    set_auto_push(factory, False)

    assert await push_if_enabled(factory, transport=google.transport()) is None
    assert google.requests == []


@pytest.mark.usefixtures("hosts_allowed")
async def test_a_client_saved_but_not_signed_in_is_not_pushed(
    factory: Factory, google: FakeGoogle
) -> None:
    from shared.secrets import encrypt

    with factory() as session:
        session.add(
            GoogleTasksConnection(
                id=1,
                client_id="cid",
                client_secret_ciphertext=encrypt("secret"),
                auto_push=True,
            )
        )
        session.commit()

    assert await push_if_enabled(factory, transport=google.transport()) is None
    assert google.requests == []


@pytest.mark.usefixtures("hosts_allowed", "signed_in")
async def test_a_pass_with_auto_push_on_pushes(
    factory: Factory, google: FakeGoogle
) -> None:
    with factory() as session:
        session.add(Todo(title="Lab 1"))
        session.commit()

    result = await push_if_enabled(factory, transport=google.transport())

    assert result is not None
    assert result.pushed == 1


async def test_the_loop_runs_a_pass_after_the_first_delay_and_again_every_interval(
    factory: Factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[float] = []

    async def counted(_factory: Factory) -> None:
        calls.append(time.monotonic())

    monkeypatch.setattr(schedule, "push_if_enabled", counted)

    async with pushing_periodically(factory, first_after=FAST, every=FAST):
        await wait_until(lambda: len(calls) >= 3)

    assert calls[1] - calls[0] >= 0.04


async def test_leaving_the_app_does_not_wait_on_the_next_pass(
    factory: Factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def nothing(_factory: Factory) -> None:
        return None

    monkeypatch.setattr(schedule, "push_if_enabled", nothing)

    async with pushing_periodically(factory):  # the real delays: a minute, fifteen
        stopping = time.monotonic()

    assert time.monotonic() - stopping < 2


async def test_a_failing_pass_does_not_end_the_loop(
    factory: Factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One bad pass waits for the next; it never takes the loop down."""
    calls: list[int] = []

    async def flaky(_factory: Factory) -> None:
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("the first pass fails")

    monkeypatch.setattr(schedule, "push_if_enabled", flaky)

    async with pushing_periodically(factory, first_after=FAST, every=FAST):
        await wait_until(lambda: len(calls) >= 2)
