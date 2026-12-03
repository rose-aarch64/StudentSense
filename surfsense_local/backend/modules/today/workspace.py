from sqlalchemy import select
from sqlalchemy.orm import Session

from modules.source_roots.managed_root import ensure_managed_root
from modules.workspaces.models import Workspace

TODAY_NAME = "Today"


def get_today_workspace(session: Session) -> Workspace:
    """The hidden workspace the Today chat's thread lives in, made on first use."""
    workspace = session.scalar(
        select(Workspace).where(Workspace.hidden.is_(True)).order_by(Workspace.id)
    )
    if workspace is None:
        workspace = Workspace(name=TODAY_NAME, hidden=True)
        session.add(workspace)
        session.flush()
        ensure_managed_root(session, workspace.id)
    return workspace


def is_today_workspace(session: Session, workspace_id: int) -> bool:
    workspace = session.get(Workspace, workspace_id)
    return workspace is not None and workspace.hidden
