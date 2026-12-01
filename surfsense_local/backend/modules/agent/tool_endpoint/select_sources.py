"""The select tool: sets which sources are ticked, in the thread's stored scope and on the page."""

from typing import Any

from sqlalchemy.orm import Session

from modules.agent.tool_endpoint.tool import Tool, ToolCallError, ToolResult
from modules.agent.tool_endpoint.turn_scope import TurnScope
from modules.agent.tool_endpoint.usable_folder import usable_folder_ids
from modules.agent.tool_endpoint.usable_source import usable_ids
from modules.chat.models import ChatThread
from modules.source_scope.schemas import SourceScope
from modules.source_scope.thread_scope import store_thread_scope, thread_ticks

# Written out flat: small local models garble a schema that refers to definitions.
LISTING: dict[str, Any] = {
    "name": "select_sources",
    "description": (
        "Choose which of the user's sources are selected for this chat, replacing "
        "the current selection: the folders and sources you list, or every source "
        "with all=true. A folder selects everything in it, now and later. An empty "
        "document_ids list with no folder_ids selects none. With add=true, what you "
        "list is added to the current selection instead, which keeps what is "
        "selected. Find the numbers with surfsense_find_sources. The new selection "
        "applies to your next search."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "document_ids": {
                "type": "array",
                "items": {"type": "integer"},
                "description": "The numbers of the sources to select.",
            },
            "folder_ids": {
                "type": "array",
                "items": {"type": "integer"},
                "description": "The numbers of the folders to select, as found with surfsense_find_sources.",
            },
            "all": {
                "type": "boolean",
                "description": "Select every source instead of a list.",
            },
            "add": {
                "type": "boolean",
                "description": "Add the listed sources to the current selection instead of replacing it.",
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


def _adding(arguments: dict[str, Any]) -> bool:
    """Whether the call adds to the selection: `add` must be a real boolean when given."""
    given = arguments.get("add")
    if given is not None and not isinstance(given, bool):
        raise ToolCallError("add is true or false.")
    return given is True


def _numbers(arguments: dict[str, Any], key: str) -> list[int] | None:
    """The numbers listed under `key`, or None when it is not given at all."""
    listed = arguments.get(key)
    if listed is None:
        return None
    if not isinstance(listed, list) or not all(
        isinstance(i, int) and not isinstance(i, bool) for i in listed
    ):
        raise ToolCallError(f"{key} is a list of numbers.")
    return list(dict.fromkeys(listed))


def _counted(documents: list[int], folders: list[int]) -> str:
    """'1 folder and 2 sources', for the answer to an add."""
    parts = []
    if folders:
        parts.append(f"{len(folders)} {'folder' if len(folders) == 1 else 'folders'}")
    if documents or not folders:
        parts.append(
            f"{len(documents)} {'source' if len(documents) == 1 else 'sources'}"
        )
    return " and ".join(parts)


def _frame(
    every: bool, adding: bool, documents: list[int], folders: list[int]
) -> dict[str, Any]:
    """What the page is told; folder_ids only when folders were chosen."""
    frame: dict[str, Any] = {
        "action": "select_sources",
        "all": every,
        "document_ids": documents,
    }
    if adding:
        frame["add"] = True
    if folders:
        frame["folder_ids"] = folders
    return frame


def select_sources(
    session: Session, scope: TurnScope, arguments: dict[str, Any]
) -> ToolResult:
    scope.require_known()
    every = _every(arguments)
    adding = _adding(arguments)
    if every and adding:
        raise ToolCallError(
            "add and all do not go together: add lists sources to add to the "
            "selection. Nothing was changed."
        )
    listed_documents = _numbers(arguments, "document_ids")
    listed_folders = _numbers(arguments, "folder_ids")
    if not every and listed_documents is None and listed_folders is None:
        raise ToolCallError(
            "Say what to select: document_ids, a list of source numbers (an "
            "empty list selects none), folder_ids, a list of folder numbers, or "
            "all=true for every source."
        )
    ids = [] if every else listed_documents or []
    folder_ids = [] if every else listed_folders or []
    unknown = [i for i in ids if i not in usable_ids(session, scope.workspace_id, ids)]
    if unknown:
        raise ToolCallError(
            f"Not ready sources of this workspace: {', '.join(map(str, unknown))}. "
            "Find the numbers with surfsense_find_sources. Nothing was changed."
        )
    missing = [
        i
        for i in folder_ids
        if i not in usable_folder_ids(session, scope.workspace_id, folder_ids)
    ]
    if missing:
        raise ToolCallError(
            f"Not folders of this workspace: {', '.join(map(str, missing))}. "
            "Find the numbers with surfsense_find_sources. Nothing was changed."
        )
    thread = session.get(ChatThread, scope.thread_id)
    if thread is None:
        raise ToolCallError("This chat no longer exists.")
    if adding:
        # Kept as the person ticked them: a folder keeps following its files, and a
        # source still indexing stays ticked, which its resolved ids would drop.
        current = thread_ticks(thread)
        ticks = current.model_copy(
            update={
                "document_ids": list(dict.fromkeys([*current.document_ids, *ids])),
                "excluded_document_ids": [
                    i for i in current.excluded_document_ids if i not in ids
                ],
                "folder_ids": list(dict.fromkeys([*current.folder_ids, *folder_ids])),
                "excluded_folder_ids": [
                    i for i in current.excluded_folder_ids if i not in folder_ids
                ],
            }
        )
    else:
        ticks = (
            SourceScope(all=True)
            if every
            else SourceScope(document_ids=ids, folder_ids=folder_ids)
        )
    _, resolved = store_thread_scope(session, thread, ticks)
    if adding:
        return ToolResult(
            f"Added {_counted(ids, folder_ids)} to the selection.",
            actions=(_frame(False, True, ids, folder_ids),),
        )
    chosen = "every source" if every else f"{len(resolved.ids)} sources"
    return ToolResult(
        f"Selected {chosen}.",
        actions=(_frame(every, False, ids, folder_ids),),
    )


SELECT_SOURCES = Tool(listing=LISTING, run=select_sources)
