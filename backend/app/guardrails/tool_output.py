"""Detect model prose that exposes internal tool instructions."""

import re

TOOL_NAMES = (
    "list_courses", "get_course_outcomes", "get_my_grades", "get_assignments",
    "search_internships", "get_internship", "match_internships", "track_application",
    "get_connections", "plan_interview_trip", "save_application", "save_profile",
)
_INTERNAL = re.compile(r"\b(?:" + "|".join(TOOL_NAMES) + r")\b|\b3ba[12]\b|\bcall\s+`[^`]+`", re.IGNORECASE)


def contains_internal_tool_text(answer: str) -> bool:
    return bool(_INTERNAL.search(answer))
