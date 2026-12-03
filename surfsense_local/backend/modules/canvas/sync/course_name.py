def name_of(course: dict) -> str:
    return course.get("name") or course.get("course_code") or f"Course {course['id']}"
