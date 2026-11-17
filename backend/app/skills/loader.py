"""Load a skill file from skills/<name>/SKILL.md."""

from __future__ import annotations

from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]


def load_skill(name: str) -> tuple[dict[str, str], str]:
    """Return the frontmatter and the instruction body.

    The frontmatter is the YAML block between the first pair of ``---`` lines.
    ``name`` and ``description`` are required. The description is the trigger,
    written as ``Use when ...``.
    """
    path = _REPO_ROOT / "skills" / name / "SKILL.md"
    if not path.is_file():
        raise FileNotFoundError(path)
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError(f"{path.name} is missing YAML frontmatter")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise ValueError(f"{path.name} frontmatter is not closed")
    metadata: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if not line.strip():
            continue
        key, separator, value = line.partition(":")
        if not separator:
            raise ValueError(f"{path.name} has a frontmatter line without a colon")
        metadata[key.strip()] = value.strip()
    if "name" not in metadata or "description" not in metadata:
        raise ValueError(f"{path.name} needs name and description")
    body = text[end + len("\n---\n") :].strip()
    return metadata, body
