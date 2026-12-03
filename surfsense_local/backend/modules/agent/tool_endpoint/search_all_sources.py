"""The Today chat's search: every workspace's ready sources, ranked together."""

import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.agent.tool_endpoint.passage_label import without_passage_tags
from modules.agent.tool_endpoint.tool import Tool, ToolCallError
from modules.agent.tool_endpoint.turn_scope import TurnScope
from modules.embedding.active import EmbeddingNotChosenError, require_active_index
from modules.source_scope.resolve import resolve_scope
from modules.source_scope.schemas import ALL_SOURCES
from modules.workspaces.models import Workspace
from shared.search import Hit, retrieve

SHOWN = 5
# Ranked per workspace before the blend, so one big workspace cannot crowd out the rest.
PASSAGES = 10
EXCERPT = 300

_NOT_READY = "SurfSense's search is not ready on this computer, so the sources cannot be searched."
_NO_MATCH = "No source matched. Try other words."

LISTING: dict[str, Any] = {
    "name": "search_all_sources",
    "description": (
        "Search the ready sources of EVERY workspace, by meaning and by keyword. Use "
        "it to answer a question from the user's documents when you do not know which "
        "workspace holds them, such as a policy, an email address or office hours. "
        "Returns the best passages, each with its source's number, its workspace and "
        "its title."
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
    """Text with no tag or quote in it, so it cannot close or fake an entry."""
    return re.sub(r'[<>"]', "", text)


def search_all(session: Session, scope: TurnScope, arguments: dict[str, Any]) -> str:
    query = arguments.get("query")
    if not isinstance(query, str) or not query.strip():
        raise ToolCallError("Give a query: the words or the question to look for.")
    # Keep numpy/onnxruntime lazy, as the chat does.
    from modules.embedding.encoder import missing_files

    try:
        index = require_active_index(session)
    except EmbeddingNotChosenError as error:
        raise ToolCallError(_NOT_READY) from error
    if missing_files(index.spec):
        raise ToolCallError(_NOT_READY)

    hits: list[tuple[Hit, str]] = []
    workspaces = session.execute(
        select(Workspace.id, Workspace.name)
        .where(Workspace.hidden.is_(False))
        .order_by(Workspace.id)
    ).all()
    for workspace_id, name in workspaces:
        ready = sorted(resolve_scope(session, workspace_id, ALL_SOURCES).ids)
        if not ready:
            continue
        for hit in retrieve(
            session, workspace_id, query, top_k=PASSAGES, document_ids=ready
        ):
            hits.append((hit, name))
    best: dict[int, tuple[Hit, str]] = {}
    for hit, name in sorted(hits, key=lambda pair: pair[0].score, reverse=True):
        best.setdefault(hit.document_id, (hit, name))
    if not best:
        return _NO_MATCH
    entries = [
        f'<source id="{hit.document_id}" workspace="{_plain(name)}" '
        f'title="{_plain(hit.title)}">\n'
        f"{_plain(without_passage_tags(hit.content).strip())[:EXCERPT]}\n</source>"
        for hit, name in list(best.values())[:SHOWN]
    ]
    return "\n\n".join(entries) + (
        "\n\nThese are the nearest passages, not confirmed answers. To read a whole "
        "source, call surfsense_read_any_source with its number."
    )


SEARCH_ALL_SOURCES = Tool(listing=LISTING, run=search_all, today_only=True)
