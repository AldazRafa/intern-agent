"""Intent Builder.

A multiple-choice wizard. The only output is a Preferences JSON object, and every
value must come from a fixed list below, so no free text reaches a model from here.
The answers are kept in data/profiles/preferences.json (gitignored), next to the passport.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.data.clean_vacancies import ROLES
from app.models import Preferences

FOLDER = Path(__file__).resolve().parents[3] / "data" / "profiles"
FILE = "preferences.json"

# The lists the wizard shows. Domains are the cleaner's role domains, so a choice matches posting data.
CHOICES: dict[str, tuple[str, ...]] = {
    "target_roles": ("internship", "junior"),
    "domains": tuple(ROLES),
    "locations": ("Antwerp", "Bruges", "Brussels", "Gent", "Kortrijk", "Leuven"),
    "languages": ("en", "nl", "fr"),
    "start_window": ("february", "september", "flexible"),
}


def collect_preferences(answers: dict) -> Preferences:
    """Validate wizard answers. Any value outside the fixed lists is a ValueError."""
    preferences = Preferences.model_validate(answers)
    for field, allowed in CHOICES.items():
        value = getattr(preferences, field)
        picked = value if isinstance(value, list) else [] if value is None else [value]
        unknown = [item for item in picked if item not in allowed]
        if unknown:
            raise ValueError(f"{field}: {', '.join(unknown)} is not one of the choices")
    if preferences.interests:
        raise ValueError("interests: the wizard has no interests step")
    return preferences


def save_preferences(preferences: Preferences, folder: Path | None = None) -> None:
    folder = folder or FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    (folder / FILE).write_text(preferences.model_dump_json(indent=2), encoding="utf-8")


def load_preferences(folder: Path | None = None) -> Preferences | None:
    path = (folder or FOLDER) / FILE
    if not path.exists():
        return None
    return Preferences.model_validate(json.loads(path.read_text(encoding="utf-8")))
