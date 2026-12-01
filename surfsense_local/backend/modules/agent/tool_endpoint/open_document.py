"""The open tool: shows one of the workspace's sources to the person, in the app's preview."""

from typing import Any

from sqlalchemy.orm import Session

from modules.agent.tool_endpoint.tool import Tool, ToolCallError, ToolResult
from modules.agent.tool_endpoint.turn_scope import TurnScope
from modules.agent.tool_endpoint.usable_source import usable_ids
from modules.documents.models import Document

# Written out flat: small local models garble a schema that refers to definitions.
LISTING: dict[str, Any] = {
    "name": "open_document",
    "description": (
        "Open one of the user's sources in the app, so they see it. Use it when "
        "they ask to open or show a source. It does not read the source for you "
        "and works on sources that are not selected. Find the number with "
        "surfsense_find_sources."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "document_id": {
                "type": "integer",
                "description": "The source's number.",
            }
        },
        "required": ["document_id"],
    },
}


def open_document(
    session: Session, scope: TurnScope, arguments: dict[str, Any]
) -> ToolResult:
    document_id = arguments.get("document_id")
    if not isinstance(document_id, int) or isinstance(document_id, bool):
        raise ToolCallError("Give document_id: the number of the source to open.")
    if document_id not in usable_ids(session, scope.workspace_id, [document_id]):
        raise ToolCallError(
            f"Source {document_id} is not a ready source of this workspace. "
            "Find the number with surfsense_find_sources."
        )
    document = session.get(Document, document_id)
    assert document is not None
    return ToolResult(
        f"Opened {document.title} for the user.",
        actions=({"action": "open_document", "document_id": document.id},),
    )


OPEN_DOCUMENT = Tool(listing=LISTING, run=open_document)
