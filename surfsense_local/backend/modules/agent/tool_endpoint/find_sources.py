"""The find tool: the workspace's sources by title, whether or not they are selected."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.agent.tool_endpoint.tool import Tool, ToolCallError
from modules.agent.tool_endpoint.turn_scope import TurnScope
from modules.agent.tool_endpoint.usable_source import usable_ids
from modules.documents.models import Document, DocumentStatus

SHOWN = 20
# Looked at before trashed ones are dropped, so a few of them cannot empty a page.
CANDIDATES = 500

# Written out flat: small local models garble a schema that refers to definitions.
LISTING: dict[str, Any] = {
    "name": "find_sources",
    "description": (
        "Find the user's sources by words in their titles, selected or not. "
        "Returns each match as its number and title. Use the numbers with "
        "surfsense_open_document and surfsense_select_sources."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Part of a source's title.",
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
    if not found:
        return f"No source has {query.strip()!r} in its title."
    lines = [f"{row.id}: {row.title}" for row in found[:SHOWN]]
    if len(found) > SHOWN:
        lines.append(f"{len(found) - SHOWN} more match: use a longer query.")
    return "\n".join(lines)


FIND_SOURCES = Tool(listing=LISTING, run=find)
