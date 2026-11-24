"""Provisional labels from the local model (#23). NOT a replacement for #32.

    python -m evaluation.judge          # writes evaluation/labels/llm_judge.csv

qwen3:8b (temperature 0) labels every pair of the pool with the same 0/1/2 scale as the
human guide. These labels let the pipeline run and give draft numbers. They are biased in
an unknown way and must be replaced by labels/final.csv from two human labellers.
"""

from __future__ import annotations

import csv
from pathlib import Path

from pydantic import BaseModel, Field

from evaluation.pool import POOL
from evaluation.profiles import load_profiles

OUT = Path(__file__).parent / "labels" / "llm_judge.csv"


class Judgement(BaseModel):
    label: int = Field(ge=0, le=2)
    reason: str


def prompt(profile: dict, posting) -> str:
    from app.guardrails.wrapping import wrap_external
    from app.skills.loader import load_skill

    _meta, body = load_skill("relevance-judge")
    student = "\n".join(
        [
            f"Student: {profile['summary']}",
            f"Wants: {profile['wants']['field']}, in {profile['wants']['city']}",
            "Skills: " + ", ".join(f"{s['name']} ({s['level'] or 'level not stated'})" for s in profile["skills"]),
            *("Did: " + item["excerpt"] for item in profile["projects"] + profile["experience"]),
        ]
    )
    job = (
        f"{posting.title} at {posting.company}, {posting.city} ({posting.type})\n"
        f"Requires: {', '.join(posting.requirements)}\n{posting.description}"
    )
    return f"{body}\n\n{wrap_external('profile', student)}\n\n{wrap_external('posting', job)}"


def main() -> None:
    from app.llm.client import complete_structured
    from app.matching.posting import load_postings

    profiles = {profile["student_id"]: profile for profile in load_profiles()}
    postings = {posting.id: posting for posting in load_postings()}
    with POOL.open(encoding="utf-8") as handle:
        pairs = [(row["profile_id"], row["posting_id"]) for row in csv.DictReader(handle)]
    with OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["profile_id", "posting_id", "label", "note"])
        for index, (profile_id, posting_id) in enumerate(pairs, start=1):
            result = complete_structured(prompt(profiles[profile_id], postings[posting_id]), Judgement)
            writer.writerow([profile_id, posting_id, result.label, result.reason.replace("\n", " ")[:200]])
            handle.flush()
            if index % 20 == 0:
                print(f"{index}/{len(pairs)}", flush=True)
    print(f"provisional labels -> {OUT}")


if __name__ == "__main__":
    main()
