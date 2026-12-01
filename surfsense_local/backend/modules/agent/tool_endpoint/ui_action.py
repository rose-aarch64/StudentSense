"""What a tool tells the page to do: a `ui-action` frame on the thread's running reply."""

import json
from collections.abc import Sequence
from typing import Any

from modules.chat.runs.run import Run


def frame(run_token: str, action: dict[str, Any]) -> bytes:
    """The frame, naming its run so a window can tell a replay from a new run."""
    payload = {"type": "ui-action", "run": run_token, **action}
    return f"data: {json.dumps(payload)}\n\n".encode()


def publish(run: Run | None, actions: Sequence[dict[str, Any]]) -> None:
    """Send each action to the run; a thread with no reply in progress has no page to tell."""
    if run is None:
        return
    for action in actions:
        run.add(frame(run.token, action))
