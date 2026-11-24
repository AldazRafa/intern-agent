"""Course hints from the public CTAI catalog. No model call."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from app.matching.aliases import text_covers
from app.matching.models import CourseHint

_CATALOG = (
    Path(__file__).resolve().parents[3]
    / "mcp_servers"
    / "leho"
    / "data"
    / "ctai_courses.json"
)
_PER_SKILL = 2


def course_hints(skills: list[str], catalog_path: Path | None = None) -> list[CourseHint]:
    """Up to two courses whose name, content, or outcome mentions the skill."""
    courses = _load(catalog_path or _CATALOG)
    hints: list[CourseHint] = []
    for skill in skills:
        found = 0
        for course in courses:
            code = _matching_outcome(skill, course)
            if code is None:
                continue
            hints.append(
                CourseHint(
                    skill=skill,
                    course_id=str(course.get("id") or ""),
                    course_name=str(course.get("name") or ""),
                    outcome_code=code,
                )
            )
            found += 1
            if found >= _PER_SKILL:
                break
    return hints


def _matching_outcome(skill: str, course: dict) -> str | None:
    outcomes = course.get("learning_outcomes") or []
    for outcome in outcomes:
        blob = f"{outcome.get('code', '')} {outcome.get('description', '')}"
        if text_covers(skill, blob):
            return str(outcome.get("code") or "")
    blob = f"{course.get('name', '')}\n{course.get('content', '')}"
    if text_covers(skill, blob):
        if outcomes:
            return str(outcomes[0].get("code") or "")
        return ""
    return None


@lru_cache(maxsize=1)
def _load_cached(path: str) -> tuple[dict, ...]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    courses = payload.get("courses") or []
    return tuple(courses)


def _load(path: Path) -> tuple[dict, ...]:
    if not path.is_file():
        return ()
    return _load_cached(str(path))
