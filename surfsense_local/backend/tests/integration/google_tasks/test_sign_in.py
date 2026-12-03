from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from sqlalchemy.orm import Session, sessionmaker

from modules.google_tasks import sign_in
from modules.google_tasks.client import GoogleRefusedError
from modules.google_tasks.models import GoogleTasksConnection
from shared.secrets import decrypt, encrypt
from tests.integration.google_tasks.conftest import FakeGoogle

pytestmark = pytest.mark.integration

Factory = sessionmaker[Session]


def saved_client(factory: Factory, client_id: str = "cid") -> None:
    with factory() as session:
        session.add(
            GoogleTasksConnection(
                id=1, client_id=client_id, client_secret_ciphertext=encrypt("secret")
            )
        )
        session.commit()


def query_of(url: str) -> dict[str, str]:
    return {key: values[0] for key, values in parse_qs(urlsplit(url).query).items()}


def test_begin_builds_a_url_with_scope_pkce_offline_and_the_loopback_redirect() -> None:
    url = sign_in.begin("cid")

    assert url.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    query = query_of(url)
    assert query["client_id"] == "cid"
    assert query["response_type"] == "code"
    assert query["scope"] == "https://www.googleapis.com/auth/tasks"
    assert query["code_challenge_method"] == "S256"
    assert len(query["code_challenge"]) == 43
    assert query["access_type"] == "offline"
    assert query["prompt"] == "consent"
    assert query["redirect_uri"] == sign_in.redirect_uri()
    assert query["state"]


def test_the_redirect_is_the_loopback_callback() -> None:
    redirect = urlsplit(sign_in.redirect_uri())
    assert (redirect.scheme, redirect.hostname) == ("http", "127.0.0.1")
    assert redirect.path == "/google-tasks/callback"


@pytest.mark.usefixtures("hosts_allowed")
def test_finish_stores_an_encrypted_refresh_token_and_turns_auto_push_on(
    factory: Factory, google: FakeGoogle
) -> None:
    saved_client(factory)
    state = query_of(sign_in.begin("cid"))["state"]

    sign_in.finish(factory, state, "good-code", transport=google.transport())

    with factory() as session:
        row = session.get(GoogleTasksConnection, 1)
        assert row.refresh_token_ciphertext != b"new-refresh"
        assert decrypt(row.refresh_token_ciphertext) == "new-refresh"
        assert row.auto_push is True
        assert row.push_error is None
    form = google.token_forms[0]
    assert form["grant_type"] == "authorization_code"
    assert form["code"] == "good-code"
    assert form["redirect_uri"] == sign_in.redirect_uri()
    assert form["code_verifier"]


@pytest.mark.usefixtures("hosts_allowed")
def test_finish_rejects_an_unknown_state(factory: Factory, google: FakeGoogle) -> None:
    saved_client(factory)

    with pytest.raises(sign_in.UnknownStateError):
        sign_in.finish(factory, "never-issued", "code", transport=google.transport())

    assert google.requests == []


@pytest.mark.usefixtures("hosts_allowed")
def test_finish_rejects_an_expired_state(factory: Factory, google: FakeGoogle) -> None:
    saved_client(factory)
    state = query_of(sign_in.begin("cid"))["state"]

    with pytest.raises(sign_in.UnknownStateError):
        sign_in.finish(
            factory,
            state,
            "code",
            transport=google.transport(),
            now=datetime.now() + timedelta(minutes=11),
        )


@pytest.mark.usefixtures("hosts_allowed")
def test_a_state_works_once(factory: Factory, google: FakeGoogle) -> None:
    saved_client(factory)
    state = query_of(sign_in.begin("cid"))["state"]
    sign_in.finish(factory, state, "good-code", transport=google.transport())

    with pytest.raises(sign_in.UnknownStateError):
        sign_in.finish(factory, state, "good-code", transport=google.transport())


@pytest.mark.usefixtures("hosts_allowed")
def test_finish_without_a_refresh_token_in_the_answer_is_refused(
    factory: Factory, google: FakeGoogle
) -> None:
    """Google sends none when the user already granted access without offline consent."""
    saved_client(factory)
    google.issued_refresh = None
    state = query_of(sign_in.begin("cid"))["state"]

    with pytest.raises(GoogleRefusedError):
        sign_in.finish(factory, state, "good-code", transport=google.transport())

    with factory() as session:
        assert session.get(GoogleTasksConnection, 1).refresh_token_ciphertext is None


@pytest.mark.usefixtures("hosts_allowed")
def test_finish_with_a_refused_code_stores_nothing(
    factory: Factory, google: FakeGoogle
) -> None:
    saved_client(factory)
    state = query_of(sign_in.begin("cid"))["state"]

    with pytest.raises(GoogleRefusedError):
        sign_in.finish(factory, state, "bad-code", transport=google.transport())

    with factory() as session:
        assert session.get(GoogleTasksConnection, 1).refresh_token_ciphertext is None
