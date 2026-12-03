import json

import httpx
import pytest

from modules.google_tasks.client import (
    GoogleApiDisabledError,
    GoogleNotFoundError,
    GoogleRateLimitedError,
    GoogleRefusedError,
    GoogleUnreachableError,
    TasksClient,
    exchange_code,
    refresh_access_token,
)


def _client(handler) -> TasksClient:
    return TasksClient("access", transport=httpx.MockTransport(handler))


def _answer(status: int, body: dict | None = None) -> httpx.Response:
    return httpx.Response(status, json=body or {})


def test_find_list_follows_pages_until_it_finds_the_title() -> None:
    """A user with many lists must not get a second SurfSense list made."""
    seen: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        token = request.url.params.get("pageToken")
        seen.append(token)
        if token is None:
            return _answer(
                200, {"items": [{"id": "a", "title": "Work"}], "nextPageToken": "t2"}
            )
        return _answer(200, {"items": [{"id": "b", "title": "SurfSense"}]})

    with _client(handler) as client:
        assert client.find_list("SurfSense") == "b"
    assert seen == [None, "t2"]


def test_find_list_returns_none_when_no_page_has_it() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return _answer(200, {"items": [{"id": "a", "title": "Work"}]})

    with _client(handler) as client:
        assert client.find_list("SurfSense") is None


def test_list_exists_is_true_for_a_list_google_has() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/users/@me/lists/L1")
        return _answer(200, {"id": "L1", "title": "SurfSense"})

    with _client(handler) as client:
        assert client.list_exists("L1") is True


def test_list_exists_is_false_for_a_list_the_user_deleted() -> None:
    with _client(lambda request: _answer(404)) as client:
        assert client.list_exists("L1") is False


def test_create_list_returns_the_new_id() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert json.loads(request.content) == {"title": "SurfSense"}
        return _answer(200, {"id": "L1", "title": "SurfSense"})

    with _client(handler) as client:
        assert client.create_list("SurfSense") == "L1"


def test_list_tasks_asks_for_completed_and_hidden_tasks_100_at_a_time() -> None:
    """A task ticked in Google's own apps comes back only with `showHidden`."""
    seen: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path.endswith("/lists/L1/tasks")
        seen.append(dict(request.url.params))
        return _answer(200, {"items": []})

    with _client(handler) as client:
        client.list_tasks("L1")

    assert seen == [{"showCompleted": "true", "showHidden": "true", "maxResults": "100"}]


def test_list_tasks_follows_pages_and_returns_every_task() -> None:
    pages = {
        None: {"items": [{"id": "a"}, {"id": "b"}], "nextPageToken": "t2"},
        "t2": {"items": [{"id": "c"}]},
    }

    def handler(request: httpx.Request) -> httpx.Response:
        return _answer(200, pages[request.url.params.get("pageToken")])

    with _client(handler) as client:
        assert [task["id"] for task in client.list_tasks("L1")] == ["a", "b", "c"]


def test_list_tasks_returns_an_empty_list_for_a_list_with_no_items() -> None:
    with _client(lambda request: _answer(200, {})) as client:
        assert client.list_tasks("L1") == []


def test_list_tasks_404_is_not_found() -> None:
    with _client(lambda request: _answer(404)) as client, pytest.raises(
        GoogleNotFoundError
    ):
        client.list_tasks("L1")


def test_insert_leaves_out_absent_fields() -> None:
    sent: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return _answer(200, {"id": "T1"})

    body = {"title": "Lab", "notes": None, "due": None, "status": "needsAction"}
    with _client(handler) as client:
        assert client.insert("L1", body) == "T1"
    assert sent == [{"title": "Lab", "status": "needsAction"}]


def test_patch_sends_null_to_clear_a_field_and_clears_completed_when_reopening() -> None:
    sent: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "PATCH"
        assert request.url.path.endswith("/lists/L1/tasks/T1")
        sent.append(json.loads(request.content))
        return _answer(200, {"id": "T1"})

    body = {"title": "Lab", "notes": None, "due": None, "status": "needsAction"}
    with _client(handler) as client:
        client.patch("L1", "T1", body)
    assert sent == [{**body, "completed": None}]


def test_patching_a_task_google_soft_deleted_is_not_found() -> None:
    """Google answers 200 with `deleted: true` for a task the user deleted."""
    answer = _answer(200, {"id": "T1", "deleted": True})
    with _client(lambda request: answer) as client, pytest.raises(GoogleNotFoundError):
        client.patch("L1", "T1", {"title": "Lab", "status": "needsAction"})


def test_list_exists_is_false_when_google_calls_the_id_a_bad_request() -> None:
    """A list id from another Google account may be answered 400, not 404."""
    with _client(lambda request: _answer(400)) as client:
        assert client.list_exists("L1") is False


def test_the_tasks_api_being_off_is_its_own_error() -> None:
    body = {"error": {"errors": [{"reason": "accessNotConfigured"}]}}
    with _client(lambda request: _answer(403, body)) as client, pytest.raises(
        GoogleApiDisabledError
    ):
        client.find_list("SurfSense")


def test_delete_uses_the_task_path() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "DELETE"
        assert request.url.path.endswith("/lists/L1/tasks/T1")
        return httpx.Response(204)

    with _client(handler) as client:
        client.delete("L1", "T1")


def test_refresh_access_token_returns_the_access_token() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://oauth2.googleapis.com/token"
        form = dict(httpx.QueryParams(request.content.decode()))
        assert form == {
            "grant_type": "refresh_token",
            "client_id": "cid",
            "client_secret": "secret",
            "refresh_token": "refresh",
        }
        return _answer(200, {"access_token": "fresh", "expires_in": 3599})

    token = refresh_access_token(
        "cid", "secret", "refresh", transport=httpx.MockTransport(handler)
    )
    assert token == "fresh"


def test_refresh_access_token_maps_invalid_grant_to_refused() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return _answer(400, {"error": "invalid_grant"})

    with pytest.raises(GoogleRefusedError):
        refresh_access_token("cid", "s", "r", transport=httpx.MockTransport(handler))


def test_exchange_code_returns_the_refresh_token() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        form = dict(httpx.QueryParams(request.content.decode()))
        assert form == {
            "grant_type": "authorization_code",
            "code": "the-code",
            "client_id": "cid",
            "client_secret": "secret",
            "redirect_uri": "http://127.0.0.1:1/google-tasks/callback",
            "code_verifier": "verifier",
        }
        return _answer(200, {"access_token": "a", "refresh_token": "kept"})

    token = exchange_code(
        "cid",
        "secret",
        "the-code",
        "verifier",
        "http://127.0.0.1:1/google-tasks/callback",
        transport=httpx.MockTransport(handler),
    )
    assert token == "kept"


def test_exchange_code_without_a_refresh_token_is_refused() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return _answer(200, {"access_token": "a"})

    with pytest.raises(GoogleRefusedError):
        exchange_code("cid", "s", "c", "v", "http://r", transport=httpx.MockTransport(handler))


def test_exchange_code_maps_invalid_grant_to_refused() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return _answer(400, {"error": "invalid_grant"})

    with pytest.raises(GoogleRefusedError):
        exchange_code("cid", "s", "c", "v", "http://r", transport=httpx.MockTransport(handler))


def test_a_429_is_rate_limited() -> None:
    with _client(lambda request: _answer(429)) as client, pytest.raises(
        GoogleRateLimitedError
    ):
        client.find_list("SurfSense")


def test_a_403_with_a_rate_limit_reason_is_rate_limited() -> None:
    body = {"error": {"errors": [{"reason": "userRateLimitExceeded"}]}}
    with _client(lambda request: _answer(403, body)) as client, pytest.raises(
        GoogleRateLimitedError
    ):
        client.find_list("SurfSense")


def test_any_other_403_is_refused() -> None:
    body = {"error": {"errors": [{"reason": "insufficientPermissions"}]}}
    with _client(lambda request: _answer(403, body)) as client, pytest.raises(
        GoogleRefusedError
    ):
        client.find_list("SurfSense")


def test_a_404_on_patch_is_not_found() -> None:
    with _client(lambda request: _answer(404)) as client, pytest.raises(
        GoogleNotFoundError
    ):
        client.patch("L1", "T1", {"title": "Lab", "status": "needsAction"})


def test_a_timeout_is_unreachable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("slow", request=request)

    with _client(handler) as client, pytest.raises(GoogleUnreachableError):
        client.find_list("SurfSense")


def test_a_server_error_is_unreachable() -> None:
    with _client(lambda request: _answer(500)) as client, pytest.raises(
        GoogleUnreachableError
    ):
        client.find_list("SurfSense")
