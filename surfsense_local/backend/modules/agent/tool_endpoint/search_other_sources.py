"""The search tool for the sources that are not selected: which of them answers what the selected ones do not."""

import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.agent.tool_endpoint.passage_label import without_passage_tags
from modules.agent.tool_endpoint.tool import Tool, ToolCallError
from modules.agent.tool_endpoint.turn_scope import TurnScope
from modules.documents.models import Document
from modules.embedding.active import EmbeddingNotChosenError, require_active_index
from modules.source_scope.resolve import resolve_scope
from modules.source_scope.schemas import ALL_SOURCES
from shared.search import retrieve

SHOWN = 5
# Passages ranked before they are folded to one per source, so five sources can show.
PASSAGES = 10
EXCERPT = 300

_NOT_READY = "SurfSense's search is not ready on this computer, so the other sources cannot be searched."
_ALL_SELECTED = (
    "Every source is already selected, so there is no other source to search."
)
_NO_MATCH = "No other source matched. Try other words."

# Written out flat: small local models garble a schema that refers to definitions.
LISTING: dict[str, Any] = {
    "name": "search_other_sources",
    "description": (
        "Search the sources that are NOT selected, by meaning and by keyword. Use it "
        "when surfsense_search_sources finds nothing or too little for what the user "
        "asked. Returns the sources that may answer it, each as its number, its title "
        "and a short passage. Tell the user which source answers and ask before you "
        "select it."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "What to look for, in the user's own words or close to them.",
            }
        },
        "required": ["query"],
    },
}


def _plain(text: str) -> str:
    """Text of a source with no tag or quote in it, so it cannot close or fake an entry."""
    return re.sub(r'[<>"]', "", text)


def search_other(session: Session, scope: TurnScope, arguments: dict[str, Any]) -> str:
    query = arguments.get("query")
    if not isinstance(query, str) or not query.strip():
        raise ToolCallError("Give a query: the words or the question to look for.")
    selected = scope.selected()
    others = sorted(
        resolve_scope(
            session, scope.workspace_id, ALL_SOURCES, exclude_document_ids=selected
        ).ids
    )
    if not others:
        return _ALL_SELECTED
    # Keep numpy/onnxruntime lazy, as the chat does.
    from modules.embedding.encoder import missing_files

    try:
        index = require_active_index(session)
    except EmbeddingNotChosenError as error:
        raise ToolCallError(_NOT_READY) from error
    if missing_files(index.spec):
        raise ToolCallError(_NOT_READY)
    hits = retrieve(
        session, scope.workspace_id, query, top_k=PASSAGES, document_ids=others
    )
    best: dict[int, str] = {}
    for hit in hits:
        best.setdefault(hit.document_id, without_passage_tags(hit.content).strip())
    if not best:
        return _NO_MATCH
    shown = list(best)[:SHOWN]
    titles = dict(
        session.execute(
            select(Document.id, Document.title).where(Document.id.in_(shown))
        ).all()
    )
    entries = [
        f'<source id="{number}" title="{_plain(titles[number])}">\n'
        f"{_plain(best[number])[:EXCERPT]}\n</source>"
        for number in shown
    ]
    now = ", ".join(str(number) for number in sorted(selected)) or "none"
    # Search always ranks something, so only the passage can say whether it answers.
    return "\n\n".join(entries) + (
        "\n\nThese are the nearest sources, not confirmed answers. Suggest one only "
        "if its passage answers the question, and ask the user before selecting it. "
        f"Selected now: {now}. To add a source, call surfsense_select_sources with "
        "the selected numbers plus that one, since it replaces the selection."
    )


SEARCH_OTHER_SOURCES = Tool(listing=LISTING, run=search_other)
