"""Keep the last passport on this machine, so tools can work for "the current student".

Files live in data/profiles/ (gitignored). The app is local and single-user; the most recent
upload is the current student.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.models.schemas import SkillPassport

FOLDER = Path(__file__).resolve().parents[3] / "data" / "profiles"
LATEST = "latest.json"


def safe_id(student_id: str) -> str:
    return "".join(char if char.isalnum() or char in "-_" else "_" for char in student_id)[:60] or "student"


def save_passport(passport: SkillPassport, folder: Path | None = None) -> Path:
    folder = folder or FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    text = passport.model_dump_json(indent=2)
    path = folder / f"{safe_id(passport.student_id)}.json"
    path.write_text(text, encoding="utf-8")
    (folder / LATEST).write_text(text, encoding="utf-8")
    return path


def load_passport(student_id: str | None = None, folder: Path | None = None) -> SkillPassport | None:
    """The named student's passport, or the latest upload when no id is given."""
    folder = folder or FOLDER
    path = folder / (f"{safe_id(student_id)}.json" if student_id else LATEST)
    if not path.exists():
        return None
    return SkillPassport.model_validate(json.loads(path.read_text(encoding="utf-8")))
