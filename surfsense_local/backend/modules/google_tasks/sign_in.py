import base64
import hashlib
import secrets
from datetime import datetime
from urllib.parse import urlencode

import httpx
from sqlalchemy.orm import Session, sessionmaker

from api.config import get_settings
from modules.google_tasks.client import exchange_code
from modules.google_tasks.consent import require_google
from modules.google_tasks.models import GoogleTasksConnection
from modules.google_tasks.pending_sign_ins import remember, take
from shared.secrets import decrypt, encrypt

SCOPE = "https://www.googleapis.com/auth/tasks"
AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"


class UnknownStateError(Exception):
    """A callback for a sign-in this API did not start, or one spent or expired."""


def redirect_uri() -> str:
    """Where Google returns the browser: the API's own loopback address.

    A Desktop client may redirect to any loopback port with no registration.
    """
    return f"http://127.0.0.1:{get_settings().browser_port()}/google-tasks/callback"


def begin(client_id: str) -> str:
    """The page the user signs in at, with PKCE and a state this API remembers."""
    verifier = secrets.token_urlsafe(64)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .rstrip(b"=")
        .decode()
    )
    state = secrets.token_urlsafe(24)
    remember(state, verifier)
    query = urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri(),
            "response_type": "code",
            "scope": SCOPE,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "state": state,
            "access_type": "offline",
            "prompt": "consent",
        }
    )
    return f"{AUTHORIZE_URL}?{query}"


def finish(
    factory: sessionmaker[Session],
    state: str,
    code: str,
    *,
    transport: httpx.BaseTransport | None = None,
    now: datetime | None = None,
) -> None:
    """Exchange the code and keep the refresh token, turning the push on."""
    verifier = take(state, now)
    if verifier is None:
        raise UnknownStateError
    with factory() as session:
        row = session.get(GoogleTasksConnection, 1)
        if row is None:
            raise UnknownStateError
        require_google(session)
        session.commit()
        client_id, client_secret = row.client_id, decrypt(row.client_secret_ciphertext)
    refresh_token = exchange_code(
        client_id, client_secret, code, verifier, redirect_uri(), transport=transport
    )
    with factory() as session:
        row = session.get(GoogleTasksConnection, 1)
        if row is None:
            raise UnknownStateError  # disconnected while the user was at Google
        row.refresh_token_ciphertext = encrypt(refresh_token)
        row.auto_push = True
        row.push_error = None
        session.commit()
