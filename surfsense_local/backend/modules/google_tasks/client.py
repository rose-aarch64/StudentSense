import httpx

TIMEOUT_SECONDS = 30
TOKEN_URL = "https://oauth2.googleapis.com/token"
TASKS_URL = "https://tasks.googleapis.com/tasks/v1"
# Not in the Tasks reference; these are Google's standard quota reasons.
_RATE_REASONS = {"rateLimitExceeded", "userRateLimitExceeded", "quotaExceeded"}
# Likewise: what Google answers when the API was never turned on for the project.
_API_OFF_REASONS = {"accessNotConfigured", "SERVICE_DISABLED"}


class GoogleRefusedError(Exception):
    """The sign-in no longer works: the refresh token was refused, or access was."""


class GoogleRateLimitedError(Exception):
    """Google asked us to slow down."""


class GoogleApiDisabledError(Exception):
    """The Tasks API is not turned on for the user's Google Cloud project."""


class GoogleNotFoundError(Exception):
    """Google answered 404: the list or task is gone."""


class GoogleUnreachableError(Exception):
    """No usable answer: the network failed or Google answered something unexpected."""


def _reasons(response: httpx.Response) -> set[str]:
    try:
        error = response.json()["error"]
        reasons = {item["reason"] for item in error.get("errors", [])}
        return reasons | {item["reason"] for item in error.get("details", [])}
    except (ValueError, KeyError, TypeError, AttributeError):
        return set()


def _check(response: httpx.Response) -> httpx.Response:
    status = response.status_code
    if response.is_success:
        return response
    if status == 429 or (status == 403 and _reasons(response) & _RATE_REASONS):
        raise GoogleRateLimitedError
    if status == 403 and _reasons(response) & _API_OFF_REASONS:
        raise GoogleApiDisabledError
    if status in (401, 403):
        raise GoogleRefusedError
    if status == 404:
        raise GoogleNotFoundError
    raise GoogleUnreachableError(f"Google answered {status}")


def _send(http: httpx.Client, method: str, url: str, **kwargs) -> httpx.Response:
    try:
        return _check(http.request(method, url, **kwargs))
    except httpx.HTTPError as error:
        raise GoogleUnreachableError(type(error).__name__) from error


def _token_request(
    data: dict[str, str], transport: httpx.BaseTransport | None
) -> dict:
    with httpx.Client(timeout=TIMEOUT_SECONDS, transport=transport) as http:
        try:
            response = http.post(TOKEN_URL, data=data)
        except httpx.HTTPError as error:
            raise GoogleUnreachableError(type(error).__name__) from error
    # The token endpoint answers a dead refresh token or a spent code with 400.
    if response.status_code == 400:
        raise GoogleRefusedError
    return _check(response).json()


def refresh_access_token(
    client_id: str,
    client_secret: str,
    refresh_token: str,
    *,
    transport: httpx.BaseTransport | None = None,
) -> str:
    """A short-lived access token for the saved refresh token."""
    return _token_request(
        {
            "grant_type": "refresh_token",
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
        },
        transport,
    )["access_token"]


def exchange_code(
    client_id: str,
    client_secret: str,
    code: str,
    verifier: str,
    redirect_uri: str,
    *,
    transport: httpx.BaseTransport | None = None,
) -> str:
    """The refresh token an authorization code buys.

    Google sends none when it did not ask for offline access afresh, so an
    answer without one is a refused sign-in.
    """
    answer = _token_request(
        {
            "grant_type": "authorization_code",
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "code_verifier": verifier,
        },
        transport,
    )
    if not answer.get("refresh_token"):
        raise GoogleRefusedError
    return answer["refresh_token"]


class TasksClient:
    """Google Tasks, for the one list SurfSense owns."""

    def __init__(
        self, access_token: str, *, transport: httpx.BaseTransport | None = None
    ) -> None:
        self._http = httpx.Client(
            base_url=TASKS_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=TIMEOUT_SECONDS,
            transport=transport,
        )

    def __enter__(self) -> "TasksClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self._http.close()

    def find_list(self, title: str) -> str | None:
        """The id of the list named `title`, following every page of lists."""
        params: dict[str, str] = {}
        while True:
            page = _send(self._http, "GET", "/users/@me/lists", params=params).json()
            for item in page.get("items", []):
                if item["title"] == title:
                    return item["id"]
            if "nextPageToken" not in page:
                return None
            params = {"pageToken": page["nextPageToken"]}

    def list_tasks(self, list_id: str) -> list[dict]:
        """Every task of the list, as Google returns them, following every page.

        A task ticked in Google's own apps is returned only with `showHidden`, so
        both flags are set. A task deleted in Google is not returned.
        """
        params = {"showCompleted": "true", "showHidden": "true", "maxResults": "100"}
        tasks: list[dict] = []
        while True:
            page = _send(
                self._http, "GET", f"/lists/{list_id}/tasks", params=params
            ).json()
            tasks.extend(page.get("items", []))
            if "nextPageToken" not in page:
                return tasks
            params = {**params, "pageToken": page["nextPageToken"]}

    def list_exists(self, list_id: str) -> bool:
        """Whether Google still has the list: the user may have deleted it.

        A list id from another Google account may be answered 404 or 400, and
        neither is documented, so both mean it is not ours to use.
        """
        try:
            response = self._http.get(f"/users/@me/lists/{list_id}")
        except httpx.HTTPError as error:
            raise GoogleUnreachableError(type(error).__name__) from error
        if response.status_code in (400, 404):
            return False
        _check(response)
        return True

    def create_list(self, title: str) -> str:
        response = _send(self._http, "POST", "/users/@me/lists", json={"title": title})
        return response.json()["id"]

    def insert(self, list_id: str, body: dict) -> str:
        """A new task; fields that are None are left out, as a new task has none."""
        present = {key: value for key, value in body.items() if value is not None}
        response = _send(self._http, "POST", f"/lists/{list_id}/tasks", json=present)
        return response.json()["id"]

    def patch(self, list_id: str, task_id: str, body: dict) -> None:
        """Brings a task in line with `body`, a None clearing the field.

        Google documents neither that null clears a field nor that a reopened
        task must have `completed` cleared; both are what the API is known to take.
        """
        sent = dict(body)
        if sent.get("status") == "needsAction":
            sent["completed"] = None
        response = _send(
            self._http, "PATCH", f"/lists/{list_id}/tasks/{task_id}", json=sent
        )
        # Google keeps a task the user deleted and answers 200 with `deleted`
        # set, so that answer, too, means the task is gone.
        try:
            deleted = response.json().get("deleted")
        except ValueError:
            deleted = False
        if deleted:
            raise GoogleNotFoundError

    def delete(self, list_id: str, task_id: str) -> None:
        """Google's answer for a task it already dropped is undocumented, so 400
        and 410, like 404, mean it is gone."""
        try:
            response = self._http.delete(f"/lists/{list_id}/tasks/{task_id}")
        except httpx.HTTPError as error:
            raise GoogleUnreachableError(type(error).__name__) from error
        if response.status_code in (400, 410):
            raise GoogleNotFoundError
        _check(response)
