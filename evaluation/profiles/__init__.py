"""Synthetic student profiles for the matching evaluation (#32, #23). All fictional."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app.models.schemas import SkillPassport

FOLDER = Path(__file__).parent


def load_profiles() -> list[dict]:
    """Every profile as written, sorted by id. Extra keys stay for the labelling tool."""
    return [json.loads(path.read_text(encoding="utf-8")) for path in sorted(FOLDER.glob("p*.json"))]


def passport(profile: dict) -> SkillPassport:
    """The part of a profile the systems may see. ``wants`` is for the labellers only."""
    return SkillPassport.model_validate({key: profile[key] for key in SkillPassport.model_fields if key in profile})
