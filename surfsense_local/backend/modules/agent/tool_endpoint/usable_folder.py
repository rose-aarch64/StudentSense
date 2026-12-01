"""Which folders the person can still tick: in this workspace, and neither trashed nor being deleted."""

from collections.abc import Iterable

from sqlalchemy.orm import Session

from modules.folders.models import Folder, FolderState

_GONE = (FolderState.TRASHED, FolderState.DELETING)


def usable_folder_ids(
    session: Session, workspace_id: int, ids: Iterable[int]
) -> set[int]:
    """The ids that name a live folder of this workspace.

    A folder under a trashed one is gone with it, as `resolve_scope` drops its files.
    """
    usable: set[int] = set()
    for folder_id in dict.fromkeys(ids):
        folder = session.get(Folder, folder_id)
        while folder is not None and folder.workspace_id == workspace_id:
            if folder.state in _GONE:
                break
            if folder.parent_id is None:
                usable.add(folder_id)
                break
            folder = session.get(Folder, folder.parent_id)
    return usable
