"""Postings loaded from data/jobs. Separate from the frozen Internship model."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field

_REPO_ROOT = Path(__file__).resolve().parents[3]
STARTER_PATH = _REPO_ROOT / "data" / "jobs" / "starter_postings.json"


class Posting(BaseModel):
    id: str
    title: str
    company: str
    city: str
    country: str
    type: str
    description: str
    requirements: list[str] = Field(default_factory=list)
    url: str = ""
    date: str = ""
    source: str = ""


class Chunk(BaseModel):
    id: str
    text: str
    posting_id: str
    type: str
    city: str
    country: str


def load_postings(path: Path | None = None) -> list[Posting]:
    raw = json.loads((path or STARTER_PATH).read_text(encoding="utf-8"))
    return [Posting.model_validate(item) for item in raw]


def chunks_for(posting: Posting) -> list[Chunk]:
    """Two chunks per posting: title plus requirements, and the description."""
    requirements = ", ".join(posting.requirements)
    title = f"{posting.title}. Requirements: {requirements}".strip()
    shared = {
        "posting_id": posting.id,
        "type": posting.type,
        "city": posting.city,
        "country": posting.country,
    }
    return [
        Chunk(id=f"{posting.id}:title", text=title, **shared),
        Chunk(id=f"{posting.id}:description", text=posting.description, **shared),
    ]
