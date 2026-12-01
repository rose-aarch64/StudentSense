from fastapi import APIRouter, HTTPException, status
from pydantic import AwareDatetime
from sqlalchemy import select

from api.dependencies import SessionDep, transact
from modules.llm.activity import ModelBusyError, model_activity, model_key
from modules.llm.providers.types import Message
from modules.llm.resolution import ModelResolutionError, resolve_generation
from modules.persona.apply import with_persona
from modules.persona.store import persona_text
from modules.today.open_tasks import load_open_tasks
from modules.today.picture import day_picture
from modules.today.reply_schema import REPLY_SCHEMA, parse_reply
from modules.today.resolve_actions import resolve_actions
from modules.today.schemas import AskReply, AskRequest, DayReply
from modules.workspaces.models import Workspace

router = APIRouter(prefix="/today", tags=["today"])

# The window reads the task list and never writes it. What it can do is on
# screen: the reply says it in `actions`, and the server resolves the names.
INSTRUCTION = """You help the user plan their day from the task list below, and you can move them around the app.

- Use only the date and the tasks given. Never invent a task, a class or a due time.
- Start with what is happening today, then what is overdue. Then suggest an order for the work, with rough blocks of time, putting what is due soonest first.
- You can only read the task list. If asked to add, move or finish a task, say you cannot yet and say what to do in the to-do list instead. Moving around the app and opening or selecting sources is different: you can do that.
- Be brief. Answer in the language of the question.

Reply as JSON with `text`, what you say, and `actions`.
- `actions` is empty unless the user asks you to switch workspace, select sources or open a source.
- switch_workspace takes `workspace`. select_sources takes `workspace` and either `titles`, the sources to select, or `all` true for "everything" or "all of them". open_document takes `title`, and `workspace` if the user said which.
- Use the user's own words for every name. Never invent one. The workspaces are listed below.
- You are not shown the sources. Never say a source is missing or refuse to open or select one: put the user's words in `titles` or `title` and the app looks them up and tells the user if there is no match."""


def _ground(session: SessionDep, payload: AskRequest):
    """Everything the answer needs from the database, read in one stretch."""
    resolved = resolve_generation(session)
    picture = day_picture(load_open_tasks(session), payload.now)
    names = session.scalars(select(Workspace.name).order_by(Workspace.name)).all()
    return resolved, picture, names


def _day(session: SessionDep, now: AwareDatetime) -> str:
    return day_picture(load_open_tasks(session), now)


@router.get("/day", response_model=DayReply, summary="The day, as text")
async def day(now: AwareDatetime, session: SessionDep) -> DayReply:
    return DayReply(text=await transact(session, _day, now))


@router.post("/ask", response_model=AskReply, summary="Ask about today")
async def ask(payload: AskRequest, session: SessionDep) -> AskReply:
    try:
        resolved, picture, names = await transact(session, _ground, payload)
    except ModelResolutionError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error

    workspaces = "\n".join(f"- {name}" for name in names) or "(none)"
    system = with_persona(
        f"{INSTRUCTION}\n\nWorkspaces:\n{workspaces}\n\n{picture}", persona_text()
    )
    messages = [
        Message("system", system),
        *(Message(turn.role, turn.text) for turn in payload.history),
        Message("user", payload.text),
    ]
    selected = resolved.selection
    key = model_key(selected.provider, selected.name, selected.connection_id)
    try:
        await model_activity.acquire_use(key)
    except ModelBusyError as error:
        # Not a 409: the page reads that as "no model chosen", and this one is.
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error
    try:
        parts = [
            delta
            async for delta in resolved.generator.chat(
                selected.name, messages, json_schema=REPLY_SCHEMA
            )
        ]
    finally:
        await model_activity.release_use(key)
    raw = "".join(parts).strip()
    reply = parse_reply(raw)
    if reply is None:
        return AskReply(text=raw)
    actions, notes = await transact(session, resolve_actions, reply.actions)
    return AskReply(text="\n".join([reply.text, *notes]).strip(), actions=actions)
