"""Application tracker (#22): one status per posting, kept in data/profiles/applications.json (gitignored).

The copilot's ``track_application`` tool and the Applications screen write this same file. Both
need the student's yes first: the agent through HumanInTheLoopMiddleware, the screen through a
confirm step.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Literal, get_args

from pydantic import BaseModel, Field

Status = Literal["saved", "applied", "interview", "offer", "rejected"]
STATUSES: tuple[str, ...] = get_args(Status)

FOLDER = Path(__file__).resolve().parents[2] / "data" / "profiles"
FILE = "applications.json"


class Application(BaseModel):
    """One tracked posting. The agent only knows the id; the screen also sends title, company and city."""

    internship_id: str = Field(min_length=1, max_length=120)
    status: Status
    title: str = Field(default="", max_length=200)
    company: str = Field(default="", max_length=200)
    city: str = Field(default="", max_length=100)
    url: str = Field(default="", max_length=500)
    updated: date | None = None


def load_applications(folder: Path | None = None) -> list[Application]:
    path = (folder or FOLDER) / FILE
    if not path.exists():
        return []
    return [Application.model_validate(row) for row in json.loads(path.read_text(encoding="utf-8"))]


def save_application(change: Application, folder: Path | None = None) -> list[Application]:
    """Add or update one posting. Fields the change leaves empty keep their old value."""
    folder = folder or FOLDER
    rows = load_applications(folder)
    old = next((row for row in rows if row.internship_id == change.internship_id), None)
    given = {key: value for key, value in change.model_dump().items() if value not in ("", None)}
    row = (old or change).model_copy(update={**given, "updated": date.today()})
    rows = [item for item in rows if item.internship_id != change.internship_id] + [row]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / FILE).write_text(json.dumps([item.model_dump(mode="json") for item in rows], indent=2), encoding="utf-8")
    return rows
