"""The select tool: sets which sources are ticked, in the thread's stored scope and on the page."""

from typing import Any

from sqlalchemy.orm import Session

from modules.agent.tool_endpoint.tool import Tool, ToolCallError, ToolResult
from modules.agent.tool_endpoint.turn_scope import TurnScope
from modules.agent.tool_endpoint.usable_source import usable_ids
from modules.chat.models import ChatThread
from modules.source_scope.schemas import SourceScope
from modules.source_scope.thread_scope import store_thread_scope

# Written out flat: small local models garble a schema that refers to definitions.
LISTING: dict[str, Any] = {
    "name": "select_sources",
    "description": (
        "Choose which of the user's sources are selected for this chat, replacing "
        "the current selection: the sources you list, or every source with "
        "all=true. An empty list selects none. Find the numbers with "
        "surfsense_find_sources. The new selection applies to your next search."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "document_ids": {
                "type": "array",
                "items": {"type": "integer"},
                "description": "The numbers of the sources to select.",
            },
            "all": {
                "type": "boolean",
                "description": "Select every source instead of a list.",
            },
        },
    },
}


def _every(arguments: dict[str, Any]) -> bool:
    """Whether the call means every source: `all` must be a real boolean when given."""
    given = arguments.get("all")
    if given is not None and not isinstance(given, bool):
        raise ToolCallError("all is true or false.")
    return given is True


def _numbers(arguments: dict[str, Any]) -> list[int]:
    """The source numbers listed; only an explicit list, even an empty one, means a choice."""
    listed = arguments.get("document_ids")
    if listed is None:
        raise ToolCallError(
            "Say what to select: document_ids, a list of source numbers (an "
            "empty list selects none), or all=true for every source."
        )
    if not isinstance(listed, list) or not all(
        isinstance(i, int) and not isinstance(i, bool) for i in listed
    ):
        raise ToolCallError("document_ids is a list of source numbers.")
    return list(dict.fromkeys(listed))


def select_sources(
    session: Session, scope: TurnScope, arguments: dict[str, Any]
) -> ToolResult:
    scope.require_known()
    every = _every(arguments)
    ids = [] if every else _numbers(arguments)
    unknown = [i for i in ids if i not in usable_ids(session, scope.workspace_id, ids)]
    if unknown:
        raise ToolCallError(
            f"Not ready sources of this workspace: {', '.join(map(str, unknown))}. "
            "Find the numbers with surfsense_find_sources. Nothing was changed."
        )
    thread = session.get(ChatThread, scope.thread_id)
    if thread is None:
        raise ToolCallError("This chat no longer exists.")
    ticks = SourceScope(all=True) if every else SourceScope(document_ids=ids)
    _, resolved = store_thread_scope(session, thread, ticks)
    chosen = "every source" if every else f"{len(resolved.ids)} sources"
    return ToolResult(
        f"Selected {chosen}.",
        actions=(
            {
                "action": "select_sources",
                "all": every,
                "document_ids": [] if every else ids,
            },
        ),
    )


SELECT_SOURCES = Tool(listing=LISTING, run=select_sources)
