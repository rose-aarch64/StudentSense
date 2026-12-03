import html

import httpx
from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse
from sqlalchemy import delete

from api.dependencies import SessionDep
from modules.egress.service import EgressDeniedError
from modules.google_tasks import sign_in
from modules.google_tasks.client import (
    GoogleRateLimitedError,
    GoogleRefusedError,
    GoogleUnreachableError,
)
from modules.google_tasks.consent import require_google
from modules.google_tasks.models import GoogleTaskLink, GoogleTasksConnection
from modules.google_tasks.push import BUSY, NOT_CONNECTED, push_tasks
from modules.google_tasks.schemas import (
    ClientWrite,
    ConnectionPatch,
    ConnectionStatus,
    PushResultRead,
    SignInStarted,
)
from shared.secrets import encrypt

router = APIRouter(prefix="/google-tasks", tags=["google-tasks"])


def _error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code, {"code": code, "message": message})


def _status(row: GoogleTasksConnection | None) -> ConnectionStatus:
    if row is None:
        return ConnectionStatus(connected=False, redirect_uri=sign_in.redirect_uri())
    return ConnectionStatus(
        connected=True,
        client_id=row.client_id,
        signed_in=row.refresh_token_ciphertext is not None,
        auto_push=row.auto_push,
        pushed_at=row.pushed_at,
        push_error=row.push_error,
        redirect_uri=sign_in.redirect_uri(),
    )


def _transport(request: Request) -> httpx.BaseTransport | None:
    """None in the app; a test sets `app.state.google_transport` to a fake Google."""
    return getattr(request.app.state, "google_transport", None)


@router.get(
    "/connection",
    response_model=ConnectionStatus,
    summary="Whether Google Tasks is set up, signed in, and how the last push went",
)
def read_connection(session: SessionDep) -> ConnectionStatus:
    return _status(session.get(GoogleTasksConnection, 1))


@router.put(
    "/client",
    response_model=ConnectionStatus,
    summary="Save the user's own Google OAuth client",
)
def save_client(payload: ClientWrite, session: SessionDep) -> ConnectionStatus:
    row = session.get(GoogleTasksConnection, 1)
    if row is None:
        row = GoogleTasksConnection(id=1)
        session.add(row)
    elif row.client_id != payload.client_id:
        # Another client cannot use the old client's refresh token.
        row.refresh_token_ciphertext = None
        row.auto_push = False
    row.client_id = payload.client_id
    row.client_secret_ciphertext = encrypt(payload.client_secret)
    session.flush()
    return _status(row)


@router.post(
    "/sign-in",
    response_model=SignInStarted,
    summary="Start signing in to Google; the user opens the returned address",
)
def start_sign_in(session: SessionDep) -> SignInStarted:
    row = session.get(GoogleTasksConnection, 1)
    if row is None:
        raise _error(
            status.HTTP_409_CONFLICT,
            "google_client_missing",
            "Save a Google OAuth client first",
        )
    require_google(session)
    return SignInStarted(authorization_url=sign_in.begin(row.client_id))


def _page(status_code: int, message: str) -> HTMLResponse:
    body = (
        '<!doctype html><meta charset="utf-8"><title>SurfSense</title>'
        f"<p>{html.escape(message)}</p>"
    )
    return HTMLResponse(body, status_code=status_code)


@router.get(
    "/callback",
    response_class=HTMLResponse,
    summary="Where Google returns the browser after the user signs in",
)
def callback(
    request: Request, state: str = "", code: str = "", error: str = ""
) -> HTMLResponse:
    if error:
        said = (
            "The Google sign-in was cancelled."
            if error == "access_denied"
            else f"Google refused the sign-in: {error}."
        )
        return _page(status.HTTP_400_BAD_REQUEST, said)
    try:
        sign_in.finish(
            request.app.state.session_factory,
            state,
            code,
            transport=_transport(request),
        )
    except sign_in.UnknownStateError:
        return _page(
            status.HTTP_400_BAD_REQUEST,
            "This sign-in expired or was already used. Start it again in SurfSense.",
        )
    except GoogleRefusedError:
        return _page(
            status.HTTP_400_BAD_REQUEST,
            "Google did not accept the sign-in. Try again in SurfSense.",
        )
    except (GoogleUnreachableError, GoogleRateLimitedError):
        return _page(status.HTTP_502_BAD_GATEWAY, "Google could not be reached.")
    except EgressDeniedError:
        return _page(
            status.HTTP_403_FORBIDDEN,
            "Allow Google in Settings > Network in SurfSense, then try again.",
        )
    return _page(
        status.HTTP_200_OK, "Signed in. You can close this tab and go back to SurfSense."
    )


@router.post(
    "/sync",
    response_model=PushResultRead,
    summary="Push the to-do list to Google now, whether or not auto-push is on",
)
def sync(request: Request) -> PushResultRead:
    factory = request.app.state.session_factory
    # A pass the user asked for may ask about Google's hosts; the timer never does.
    with factory() as session:
        row = session.get(GoogleTasksConnection, 1)
        if row is None or row.refresh_token_ciphertext is None:
            raise _error(
                status.HTTP_409_CONFLICT,
                NOT_CONNECTED,
                "Google Tasks is not signed in",
            )
        require_google(session)
        session.commit()
    result = push_tasks(factory, transport=_transport(request))
    if result.error == BUSY:
        raise _error(
            status.HTTP_409_CONFLICT, BUSY, "A push is already running; try again"
        )
    if result.error == NOT_CONNECTED:
        raise _error(
            status.HTTP_409_CONFLICT, NOT_CONNECTED, "Google Tasks is not signed in"
        )
    return PushResultRead(
        pushed=result.pushed, deleted=result.deleted, error=result.error
    )


@router.patch(
    "/connection",
    response_model=ConnectionStatus,
    summary="Turn the timed push on or off",
)
def change_connection(
    payload: ConnectionPatch, session: SessionDep
) -> ConnectionStatus:
    row = session.get(GoogleTasksConnection, 1)
    if row is None:
        raise _error(
            status.HTTP_409_CONFLICT, NOT_CONNECTED, "Google Tasks is not set up"
        )
    row.auto_push = payload.auto_push
    session.flush()
    return _status(row)


@router.delete(
    "/connection",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Disconnect Google Tasks and forget its secrets; the Google list stays",
)
def disconnect(session: SessionDep) -> Response:
    row = session.get(GoogleTasksConnection, 1)
    if row is not None:
        session.delete(row)
    session.execute(delete(GoogleTaskLink))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
