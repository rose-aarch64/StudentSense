"""The reply Today asks its model for: words, and what to do on screen, named by the user's own words."""

import json
from dataclasses import dataclass
from typing import Any

ACTIONS = ("switch_workspace", "select_sources", "open_document")

# Written out flat: small local models garble a schema that refers to definitions.
REPLY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "text": {"type": "string"},
        "actions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": list(ACTIONS)},
                    "workspace": {"type": "string"},
                    "title": {"type": "string"},
                    "titles": {"type": "array", "items": {"type": "string"}},
                    "all": {"type": "boolean"},
                },
                "required": ["action"],
            },
        },
    },
    "required": ["text", "actions"],
}


@dataclass(frozen=True)
class ModelAction:
    action: str
    workspace: str | None
    title: str | None
    titles: tuple[str, ...]
    all: bool


@dataclass(frozen=True)
class ModelReply:
    text: str
    actions: tuple[ModelAction, ...]


def _action(item: object) -> ModelAction | None:
    if not isinstance(item, dict) or item.get("action") not in ACTIONS:
        return None
    workspace, title = item.get("workspace"), item.get("title")
    titles = item.get("titles")
    return ModelAction(
        item["action"],
        workspace if isinstance(workspace, str) else None,
        title if isinstance(title, str) else None,
        tuple(t for t in titles if isinstance(t, str))
        if isinstance(titles, list)
        else (),
        item.get("all") is True,
    )


def parse_reply(raw: str) -> ModelReply | None:
    """The reply, or None when `raw` is not one: llama.cpp can answer a schema request unconstrained."""
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("text"), str):
        return None
    items = data.get("actions")
    actions = [_action(item) for item in items] if isinstance(items, list) else []
    return ModelReply(data["text"], tuple(a for a in actions if a is not None))
