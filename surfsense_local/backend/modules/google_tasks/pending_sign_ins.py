import threading
from datetime import datetime, timedelta

# Long enough to read Google's consent screen; a restart ends every sign-in.
LIFETIME = timedelta(minutes=10)

# state -> (PKCE verifier, when it stops being valid). In memory on purpose: the
# verifier never touches the database.
_pending: dict[str, tuple[str, datetime]] = {}
_lock = threading.Lock()


def remember(state: str, verifier: str, now: datetime | None = None) -> None:
    now = now or datetime.now()
    with _lock:
        _forget_expired(now)
        _pending[state] = (verifier, now + LIFETIME)


def take(state: str, now: datetime | None = None) -> str | None:
    """The verifier for `state`, once: a state is spent when it is read."""
    with _lock:
        _forget_expired(now or datetime.now())
        entry = _pending.pop(state, None)
    return entry[0] if entry else None


def _forget_expired(now: datetime) -> None:
    for state in [s for s, (_, expires) in _pending.items() if expires <= now]:
        del _pending[state]
