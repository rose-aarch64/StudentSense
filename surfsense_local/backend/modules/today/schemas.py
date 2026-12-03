from typing import Literal

from pydantic import BaseModel, ConfigDict


class TodayAction(BaseModel):
    """What the page does on screen, with the names already resolved to ids."""

    model_config = ConfigDict(extra="forbid")

    action: Literal["switch_workspace", "select_sources", "open_document"]
    workspace_id: int
    workspace_name: str
    document_ids: list[int] = []
    all: bool = False
    # The source's own title, for the line the page shows.
    title: str | None = None


class DayReply(BaseModel):
    text: str
