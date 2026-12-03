"""Turns the names Today's model used into the ids the page acts on, or a sentence saying why not."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.agent.tool_endpoint.usable_source import usable_ids
from modules.documents.models import Document, DocumentStatus
from modules.today.reply_schema import ModelAction
from modules.today.schemas import TodayAction
from modules.workspaces.models import Workspace

# Candidates a sentence names: enough to choose from, not a list to read.
NAMED = 5


class _Resolver:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.workspaces: dict[int, str] = dict(
            session.execute(
                select(Workspace.id, Workspace.name)
                .where(Workspace.hidden.is_(False))
                .order_by(Workspace.name, Workspace.id)
            ).all()
        )

    def workspace(self, name: str) -> tuple[int | None, str | None]:
        """The workspace the words name: exactly, or the one that holds them."""
        wanted = name.strip().casefold()
        exact = [i for i, n in self.workspaces.items() if n.casefold() == wanted]
        if len(exact) == 1:
            return exact[0], None
        partial = [i for i, n in self.workspaces.items() if wanted in n.casefold()]
        if len(partial) == 1:
            return partial[0], None
        if not partial:
            return None, f"There is no workspace called {name.strip()!r}."
        named = ", ".join(self.workspaces[i] for i in partial[:NAMED])
        return None, f"{name.strip()!r} could be more than one workspace: {named}."

    def source(
        self, title: str, workspace_ids: Sequence[int]
    ) -> tuple[tuple[int, str, int] | None, str | None]:
        """The one usable source the title names, as id, title and workspace."""
        wanted = title.strip()
        rows = self.session.execute(
            select(Document.id, Document.title, Document.workspace_id)
            .where(
                Document.workspace_id.in_(workspace_ids),
                Document.status == DocumentStatus.READY,
                Document.title.icontains(wanted, autoescape=True),
            )
            .order_by(Document.title, Document.id)
        ).all()
        usable: set[int] = set()
        for workspace_id in {row.workspace_id for row in rows}:
            ids = [r.id for r in rows if r.workspace_id == workspace_id]
            usable |= usable_ids(self.session, workspace_id, ids)
        found = [row for row in rows if row.id in usable]
        if not found:
            return None, f"I found no source called {wanted!r}."
        exact = [row for row in found if row.title.casefold() == wanted.casefold()]
        pick = exact if len(exact) == 1 else found
        if len(pick) == 1:
            row = pick[0]
            return (row.id, row.title, row.workspace_id), None
        named = ", ".join(
            f"{row.title} ({self.workspaces[row.workspace_id]})"
            for row in found[:NAMED]
        )
        return None, f"{wanted!r} could be more than one source: {named}."


def resolve_actions(
    session: Session, actions: Sequence[ModelAction]
) -> tuple[list[TodayAction], list[str]]:
    """The actions that could be resolved, and a sentence for each that could not."""
    resolver = _Resolver(session)
    resolved: list[TodayAction] = []
    notes: list[str] = []
    for item in actions:
        scope_ids = list(resolver.workspaces)
        workspace_id = None
        # Spaces are no name: they would match every source, and a lone workspace.
        named = (item.workspace or "").strip()
        title = (item.title or "").strip()
        if named:
            workspace_id, note = resolver.workspace(named)
            if note:
                notes.append(note)
                continue
            scope_ids = [workspace_id]
        if item.action == "switch_workspace":
            if workspace_id is not None:
                resolved.append(_action(resolver, item, workspace_id))
        elif item.action == "open_document":
            if not title:
                continue
            found, note = resolver.source(title, scope_ids)
            if note or found is None:
                notes.append(note or "")
                continue
            resolved.append(_action(resolver, item, found[2], [found[0]], found[1]))
        elif workspace_id is None:
            notes.append("Say which workspace to select sources in.")
        elif item.all:
            resolved.append(_action(resolver, item, workspace_id, all_=True))
        else:
            ids: list[int] = []
            missing = None
            for wanted in (t.strip() for t in item.titles):
                if not wanted:
                    continue
                found, note = resolver.source(wanted, [workspace_id])
                if note or found is None:
                    missing = note
                    break
                ids.append(found[0])
            if missing:
                notes.append(missing)
            elif ids:
                resolved.append(_action(resolver, item, workspace_id, ids))
    return resolved, notes


def _action(
    resolver: _Resolver,
    item: ModelAction,
    workspace_id: int,
    document_ids: list[int] | None = None,
    title: str | None = None,
    *,
    all_: bool = False,
) -> TodayAction:
    return TodayAction(
        action=item.action,  # type: ignore[arg-type]
        workspace_id=workspace_id,
        workspace_name=resolver.workspaces[workspace_id],
        document_ids=document_ids or [],
        all=all_,
        title=title,
    )
