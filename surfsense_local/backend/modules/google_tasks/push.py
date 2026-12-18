import logging
import threading
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from modules.egress.service import EgressDeniedError
from modules.google_tasks.client import (
    GoogleApiDisabledError,
    GoogleNotFoundError,
    GoogleRateLimitedError,
    GoogleRefusedError,
    GoogleUnreachableError,
    TasksClient,
    refresh_access_token,
)
from modules.google_tasks.consent import require_google
from modules.google_tasks.mapping import content_hash, task_body
from modules.google_tasks.models import GoogleTaskLink, GoogleTasksConnection
from modules.google_tasks.pull import apply_google
from modules.todos.models import Todo
from shared.secrets import UnreadableSecretError, decrypt

logger = logging.getLogger(__name__)

LIST_TITLE = "SurfSense"
NOT_CONNECTED = "google_not_connected"
BUSY = "google_tasks_busy"
# What can stop a pass, as the code Settings words for the user. A 404 that no
# recovery handles means the list went away mid-pass; the next pass finds out.
_FAILURES: tuple[tuple[type[Exception], str], ...] = (
    (UnreadableSecretError, "google_token_unreadable"),
    (GoogleRefusedError, "google_token_refused"),
    (GoogleRateLimitedError, "google_rate_limited"),
    (GoogleApiDisabledError, "google_api_disabled"),
    (GoogleUnreachableError, "google_unreachable"),
    (GoogleNotFoundError, "google_unreachable"),
    (EgressDeniedError, "egress_disabled"),
)

# One pass at a time: the timer and Sync now must not race on the links.
_LOCK = threading.Lock()


@dataclass(frozen=True)
class PushResult:
    # To-dos inserted or patched, and Google tasks deleted.
    pushed: int
    deleted: int
    # The code recorded for a pass that could not finish, else None.
    error: str | None


@dataclass
class _Tally:
    pushed: int = 0
    deleted: int = 0


@dataclass(frozen=True)
class _Credentials:
    client_id: str
    client_secret: str
    refresh_token: str
    list_id: str | None


class _NotSignedInError(Exception):
    """No connection, or a client saved but never signed in."""


def push_tasks(
    factory: sessionmaker[Session], *, transport: httpx.BaseTransport | None = None
) -> PushResult:
    """Bring the Google list in line with the to-do list, one way.

    A pass that cannot run records why on the connection and changes no task. A
    pass that finds another running, or no sign-in, records nothing.
    """
    if not _LOCK.acquire(blocking=False):
        return PushResult(0, 0, BUSY)
    try:
        return _locked(factory, transport)
    finally:
        _LOCK.release()


def _locked(
    factory: sessionmaker[Session], transport: httpx.BaseTransport | None
) -> PushResult:
    tally = _Tally()
    try:
        credentials = _read(factory)
        _push(factory, credentials, transport, tally)
    except _NotSignedInError:
        return PushResult(0, 0, NOT_CONNECTED)
    except tuple(kind for kind, _ in _FAILURES) as failure:
        code = next(code for kind, code in _FAILURES if isinstance(failure, kind))
        # The code is all Settings keeps; the log keeps what Google answered.
        logger.warning("google tasks pass failed: %s: %r", code, failure)
        _record(factory, pushed_at=None, error=code)
        return PushResult(tally.pushed, tally.deleted, code)
    _record(factory, pushed_at=datetime.now(UTC), error=None)
    return PushResult(tally.pushed, tally.deleted, None)


def _read(factory: sessionmaker[Session]) -> _Credentials:
    """The decrypted sign-in, once Google's hosts are allowed.

    A session of its own, closed at once, so no lock is held while Google is called.
    """
    with factory() as session:
        row = session.get(GoogleTasksConnection, 1)
        if row is None or row.refresh_token_ciphertext is None:
            raise _NotSignedInError
        require_google(session)
        # Stamps the hosts' last call, which the pass is about to make.
        session.commit()
        return _Credentials(
            row.client_id,
            decrypt(row.client_secret_ciphertext),
            decrypt(row.refresh_token_ciphertext),
            row.list_id,
        )


def _push(
    factory: sessionmaker[Session],
    credentials: _Credentials,
    transport: httpx.BaseTransport | None,
    tally: _Tally,
) -> None:
    access = refresh_access_token(
        credentials.client_id,
        credentials.client_secret,
        credentials.refresh_token,
        transport=transport,
    )
    with TasksClient(access, transport=transport) as google:
        list_id = _ensure_list(factory, google, credentials.list_id)
        # Read before pushing, so a change made in Google is adopted first and a
        # push cannot undo it. Google is read with no session open.
        apply_google(factory, google.list_tasks(list_id))
        bodies, links = _snapshot(factory)
        for todo_id, body in bodies.items():
            _push_todo(factory, google, list_id, todo_id, body, links.get(todo_id))
            if todo_id not in links or links[todo_id][1] != content_hash(body):
                tally.pushed += 1
        for todo_id in links.keys() - bodies.keys():
            _delete_task(factory, google, list_id, todo_id, links[todo_id][0])
            tally.deleted += 1


def _ensure_list(
    factory: sessionmaker[Session], google: TasksClient, saved: str | None
) -> str:
    """The SurfSense list's id, made again if the user deleted it in Google."""
    if saved is not None and google.list_exists(saved):
        return saved
    found = google.find_list(LIST_TITLE) or google.create_list(LIST_TITLE)
    with factory() as session:
        # Links point into the old list, so they are stale whatever replaced it.
        session.execute(delete(GoogleTaskLink))
        row = session.get(GoogleTasksConnection, 1)
        if row is not None:
            row.list_id = found
        session.commit()
    return found


def _snapshot(
    factory: sessionmaker[Session],
) -> tuple[dict[int, dict], dict[int, tuple[str, str]]]:
    """Every to-do's body and every link, read in one short session."""
    with factory() as session:
        bodies = {
            todo.id: task_body(todo)
            for todo in session.scalars(select(Todo).order_by(Todo.id))
        }
        links = {
            link.todo_id: (link.google_task_id, link.content_hash)
            for link in session.scalars(select(GoogleTaskLink))
        }
    return bodies, links


def _push_todo(
    factory: sessionmaker[Session],
    google: TasksClient,
    list_id: str,
    todo_id: int,
    body: dict,
    link: tuple[str, str] | None,
) -> None:
    digest = content_hash(body)
    if link is not None and link[1] == digest:
        return
    if link is None:
        task_id = google.insert(list_id, body)
    else:
        try:
            google.patch(list_id, link[0], body)
            task_id = link[0]
        except GoogleNotFoundError:
            # The user deleted just this task in Google.
            task_id = google.insert(list_id, body)
    with factory() as session:
        session.merge(
            GoogleTaskLink(
                todo_id=todo_id,
                google_task_id=task_id,
                content_hash=digest,
                google_done=body["status"] == "completed",
            )
        )
        session.commit()


def _delete_task(
    factory: sessionmaker[Session],
    google: TasksClient,
    list_id: str,
    todo_id: int,
    task_id: str,
) -> None:
    try:
        google.delete(list_id, task_id)
    except GoogleNotFoundError:
        pass  # Already gone from Google: only the link is left to drop.
    with factory() as session:
        session.execute(delete(GoogleTaskLink).where(GoogleTaskLink.todo_id == todo_id))
        session.commit()


def _record(
    factory: sessionmaker[Session], *, pushed_at: datetime | None, error: str | None
) -> None:
    """How the pass went, for Settings; a connection deleted mid-pass records nothing."""
    with factory() as session:
        row = session.get(GoogleTasksConnection, 1)
        if row is None:
            return
        if error is None:
            row.pushed_at = pushed_at
        row.push_error = error
        session.commit()
