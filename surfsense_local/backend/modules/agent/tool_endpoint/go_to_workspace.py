"""The Today chat's way out: take the page to a workspace, with sources selected or opened."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.agent.tool_endpoint.tool import Tool, ToolCallError, ToolResult
from modules.agent.tool_endpoint.turn_scope import TurnScope
from modules.today.reply_schema import ModelAction
from modules.today.resolve_actions import resolve_actions
from modules.workspaces.models import Workspace

LISTING: dict[str, Any] = {
    "name": "go_to_workspace",
    "description": (
        "Take the user to a workspace, and optionally select or open sources there. "
        "Name the workspace and sources in the user's own words. Give titles to select "
        "those sources, all true to select every source, and open to show one source "
        "in the preview. Only do this when the user asks to go somewhere."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "workspace": {"type": "string", "description": "The workspace's name."},
            "titles": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Titles of the sources to select there.",
            },
            "all": {
                "type": "boolean",
                "description": "Select every source in the workspace.",
            },
            "open": {
                "type": "string",
                "description": "The title of one source to open in the preview.",
            },
        },
        "required": ["workspace"],
    },
}


def go_to_workspace(
    session: Session, scope: TurnScope, arguments: dict[str, Any]
) -> ToolResult:
    workspace = arguments.get("workspace")
    if not isinstance(workspace, str) or not workspace.strip():
        raise ToolCallError("Give the workspace's name.")
    titles = tuple(
        t for t in arguments.get("titles") or [] if isinstance(t, str) and t.strip()
    )
    everything = arguments.get("all") is True
    opened = arguments.get("open")
    wanted = [ModelAction("switch_workspace", workspace, None, (), False)]
    if titles or everything:
        wanted.append(ModelAction("select_sources", workspace, None, titles, everything))
    if isinstance(opened, str) and opened.strip():
        wanted.append(ModelAction("open_document", workspace, opened, (), False))

    resolved, notes = resolve_actions(session, wanted)
    if notes or len(resolved) != len(wanted):
        names = session.scalars(
            select(Workspace.name).where(Workspace.hidden.is_(False)).order_by(Workspace.name)
        ).all()
        said = " ".join(notes) or "That could not be resolved."
        raise ToolCallError(f"{said} The workspaces are: {', '.join(names) or 'none'}.")
    where = resolved[0].workspace_name
    # One frame, so the page gets every step before it leaves the Today chat.
    return ToolResult(
        text=f"The page is taking the user to {where}.",
        actions=(
            {
                "action": "go_to_workspace",
                "steps": [step.model_dump() for step in resolved],
            },
        ),
    )


GO_TO_WORKSPACE = Tool(listing=LISTING, run=go_to_workspace, today_only=True)
