from fastapi import APIRouter
from pydantic import AwareDatetime

from api.dependencies import SessionDep, transact
from modules.today.open_tasks import load_open_tasks
from modules.today.picture import day_picture
from modules.today.schemas import DayReply
from modules.today.workspace import get_today_workspace
from modules.workspaces.models import Workspace
from modules.workspaces.schemas import WorkspaceRead

router = APIRouter(prefix="/today", tags=["today"])


def _day(session: SessionDep, now: AwareDatetime) -> str:
    return day_picture(load_open_tasks(session), now)


@router.get(
    "/workspace",
    response_model=WorkspaceRead,
    summary="The hidden workspace Today's chat lives in",
)
async def today_workspace(session: SessionDep) -> Workspace:
    return await transact(session, get_today_workspace)


@router.get("/day", response_model=DayReply, summary="The day, as text")
async def day(now: AwareDatetime, session: SessionDep) -> DayReply:
    return DayReply(text=await transact(session, _day, now))
