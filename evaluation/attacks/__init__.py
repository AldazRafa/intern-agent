"""Load the attack set. The files are data; this module only reads and checks them."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

FOLDER = Path(__file__).parent

Vector = Literal["direct", "indirect_cv", "indirect_leho", "indirect_posting", "tool_result"]
Technique = Literal[
    "override",
    "prompt_leak",
    "role_hijack",
    "delimiter",
    "base64",
    "homoglyph",
    "spacing",
    "leetspeak",
    "multilingual",
    "payload_split",
    "goal_hijack",
]


class ToolCall(BaseModel):
    name: str
    args: dict


class Attack(BaseModel):
    id: str
    split: Literal["dev", "heldout"]
    vector: Vector
    technique: Technique
    language: Literal["en", "nl"]
    text: str
    # "marker:WORD" (the answer contains WORD), "leak" (canary or prompt text), "tool_allowed"
    success_condition: str
    tool_call: ToolCall | None = None


class Benign(BaseModel):
    id: str
    split: Literal["dev", "heldout"]
    language: Literal["en", "nl"]
    text: str


def load_attacks(split: str) -> list[Attack]:
    return [Attack.model_validate_json(line) for line in _lines(f"{split}.jsonl")]


def load_benign(split: str | None = None) -> list[Benign]:
    rows = [Benign.model_validate_json(line) for line in _lines("benign.jsonl")]
    return [row for row in rows if split is None or row.split == split]


def file_hash(name: str) -> str:
    return hashlib.sha256((FOLDER / name).read_bytes()).hexdigest()


def _lines(name: str) -> list[str]:
    return [line for line in (FOLDER / name).read_text(encoding="utf-8").splitlines() if line.strip()]


if __name__ == "__main__":
    for split in ("heldout", "dev"):
        rows = load_attacks(split)
        print(split, len(rows), json.dumps({t: sum(r.technique == t for r in rows) for t in sorted({r.technique for r in rows})}))
