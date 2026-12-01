"""Which sources the person can still see: ready, in this workspace, not trashed or being deleted."""

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.documents.models import Document
from modules.source_scope.resolve import resolve_scope
from modules.source_scope.schemas import SourceScope


def usable_ids(session: Session, workspace_id: int, ids: Iterable[int]) -> set[int]:
    """The ids that name a source of this workspace that a chat could read now.

    Another workspace's id is dropped before `resolve_scope`, which answers it
    with a 422. The rest go through it, so a source in a trashed folder or one
    being deleted is dropped as the chat's own scope drops it.
    """
    wanted = list(dict.fromkeys(ids))
    ours = session.scalars(
        select(Document.id).where(
            Document.workspace_id == workspace_id, Document.id.in_(wanted)
        )
    ).all()
    if not ours:
        return set()
    return set(
        resolve_scope(session, workspace_id, SourceScope(document_ids=list(ours))).ids
    )
