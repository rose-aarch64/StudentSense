"""The Today chat's to-do list: the day as the to-do screen sorts it."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from modules.agent.tool_endpoint.tool import Tool
from modules.agent.tool_endpoint.turn_scope import TurnScope
from modules.today.open_tasks import load_open_tasks
from modules.today.picture import day_picture

LISTING: dict[str, Any] = {
    "name": "list_open_todos",
    "description": (
        "List the user's open to-dos across every workspace, grouped by when they "
        "are due, with each task's subject and a mark on the high-priority ones. Use "
        "it to answer what is due, or to plan the day. It is read only."
    ),
    "inputSchema": {"type": "object", "properties": {}},
}


def list_open_todos(
    session: Session, scope: TurnScope, arguments: dict[str, Any]
) -> str:
    return day_picture(load_open_tasks(session), datetime.now(UTC))


LIST_OPEN_TODOS = Tool(listing=LISTING, run=list_open_todos, today_only=True)
