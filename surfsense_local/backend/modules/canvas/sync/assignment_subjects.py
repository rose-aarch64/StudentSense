from modules.canvas.client import CanvasClient, CanvasNotFoundError

# The longest subject the to-do list accepts.
MAX_SUBJECT = 200


def read_subjects(
    canvas: CanvasClient, course_id: int, course_name: str, assignments: list[dict]
) -> dict[int, str]:
    """The tag each assignment's task starts with: `Course/Group`, or the course alone.

    A course whose groups Canvas will not list tags every task with the course.
    """
    if not course_name:
        return {}
    group_of: dict[int, str] = {}
    try:
        groups = canvas.get_all(
            f"/courses/{course_id}/assignment_groups", {"include[]": "assignments"}
        )
    except CanvasNotFoundError:
        groups = []
    for group in groups:
        for assignment in group.get("assignments") or []:
            group_of[assignment["id"]] = group["name"]
    return {
        a["id"]: (
            f"{course_name}/{group_of[a['id']]}" if a["id"] in group_of else course_name
        )[:MAX_SUBJECT]
        for a in assignments
    }
