"""The Today chat's read: one ready source's text, from whichever workspace holds it."""

import re
from typing import Any

from sqlalchemy.orm import Session

from modules.agent.tool_endpoint.tool import Tool, ToolCallError
from modules.agent.tool_endpoint.turn_scope import TurnScope
from modules.documents.models import Document, DocumentStatus
from modules.workspaces.models import Workspace

# About 5,000 words: enough for a syllabus, small enough for a local model's window.
MAX_CHARS = 30_000

LISTING: dict[str, Any] = {
    "name": "read_any_source",
    "description": (
        "Read the text of one source, from any workspace, by the number "
        "surfsense_search_all_sources gave. Use it to confirm a detail such as a "
        "policy or an email address before you quote it."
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


def _plain(text: str) -> str:
    return re.sub(r'[<>"]', "", text)


def read_any(session: Session, scope: TurnScope, arguments: dict[str, Any]) -> str:
    document_id = arguments.get("document_id")
    if not isinstance(document_id, int) or isinstance(document_id, bool):
        raise ToolCallError("document_id must be a number: the source's number.")
    document = session.get(Document, document_id)
    workspace = session.get(Workspace, document.workspace_id) if document else None
    if (
        document is None
        or workspace is None
        or workspace.hidden
        or document.status is not DocumentStatus.READY
    ):
        raise ToolCallError(f"There is no ready source {document_id}.")
    text = (document.content or "").strip()
    if not text:
        raise ToolCallError(f"Source {document_id} has no text to read.")
    note = ""
    if len(text) > MAX_CHARS:
        text, note = text[:MAX_CHARS], f"\n\n(Cut after {MAX_CHARS} characters.)"
    return (
        f'<source id="{document_id}" workspace="{_plain(workspace.name)}" '
        f'title="{_plain(document.title)}">\n{text}\n</source>{note}'
    )


READ_ANY_SOURCE = Tool(listing=LISTING, run=read_any, today_only=True)
