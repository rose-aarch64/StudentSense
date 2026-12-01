"""The find tool: the workspace's sources by title, whether or not they are selected."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.agent.tool_endpoint.tool import Tool, ToolCallError
from modules.agent.tool_endpoint.turn_scope import TurnScope
from modules.agent.tool_endpoint.usable_folder import usable_folder_ids
from modules.agent.tool_endpoint.usable_source import usable_ids
from modules.documents.models import Document, DocumentStatus
from modules.folders.models import Folder, FolderState
from modules.source_scope.resolve import resolve_scope
from modules.source_scope.schemas import SourceScope

SHOWN = 20
# Looked at before trashed ones are dropped, so a few of them cannot empty a page.
CANDIDATES = 500

# Written out flat: small local models garble a schema that refers to definitions.
LISTING: dict[str, Any] = {
    "name": "find_sources",
    "description": (
        "Find the user's folders and sources by words in their names, selected "
        "or not. Returns each folder as 'folder N: name (how many sources)' and "
        "each source as 'N: title'. Use a source's number with "
        "surfsense_open_document and surfsense_select_sources document_ids, and "
        "a folder's number with surfsense_select_sources folder_ids."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Part of a folder's name or a source's title.",
            }
        },
        "required": ["query"],
    },
}


def find(session: Session, scope: TurnScope, arguments: dict[str, Any]) -> str:
    query = arguments.get("query")
    if not isinstance(query, str) or not query.strip():
        raise ToolCallError("Give a query: part of the title to look for.")
    matching = (
        Document.workspace_id == scope.workspace_id,
        Document.status == DocumentStatus.READY,
        Document.title.icontains(query.strip(), autoescape=True),
    )
    candidates = session.execute(
        select(Document.id, Document.title)
        .where(*matching)
        .order_by(Document.title, Document.id)
        .limit(CANDIDATES)
    ).all()
    # Trashed and deleting folders' sources are dropped as a chat's scope drops them.
    usable = usable_ids(session, scope.workspace_id, [row.id for row in candidates])
    found = [row for row in candidates if row.id in usable]
    lines = [*_folder_lines(session, scope.workspace_id, query.strip())]
    lines += [f"{row.id}: {row.title}" for row in found]
    if not lines:
        return f"No source or folder has {query.strip()!r} in its name."
    if len(lines) > SHOWN:
        lines = [
            *lines[:SHOWN],
            f"{len(lines) - SHOWN} more match: use a longer query.",
        ]
    return "\n".join(lines)


def _folder_lines(session: Session, workspace_id: int, query: str) -> list[str]:
    """Each live folder whose name matches, with the ready sources it holds now."""
    folders = session.execute(
        select(Folder.id, Folder.name)
        .where(
            Folder.workspace_id == workspace_id,
            Folder.state == FolderState.READY,
            Folder.name.icontains(query, autoescape=True),
        )
        .order_by(Folder.name, Folder.id)
        .limit(CANDIDATES)
    ).all()
    usable = usable_folder_ids(session, workspace_id, [row.id for row in folders])
    lines = []
    for row in folders:
        if row.id not in usable:
            continue
        held = len(
            resolve_scope(session, workspace_id, SourceScope(folder_ids=[row.id])).ids
        )
        noun = "source" if held == 1 else "sources"
        lines.append(f"folder {row.id}: {row.name} ({held} {noun})")
    return lines


FIND_SOURCES = Tool(listing=LISTING, run=find)
