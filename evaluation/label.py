"""Label the pool by hand (#32). One person per file; never open the other person's file.

    python -m evaluation.label --labeller salim
    python -m evaluation.label --labeller rafael

Shows one profile and one posting at a time, without system names. Type 0, 1 or 2 (see
evaluation/LABELLING_GUIDE.md), an optional note after a space, s to skip, q to stop.
Answers are saved after every pair, so you can stop and continue later.
"""

from __future__ import annotations

import argparse
import csv
import textwrap
from pathlib import Path

from evaluation.pool import POOL
from evaluation.profiles import load_profiles

LABELS = Path(__file__).parent / "labels"


def done(path: Path) -> set[tuple[str, str]]:
    if not path.exists():
        return set()
    with path.open(encoding="utf-8") as handle:
        return {(row["profile_id"], row["posting_id"]) for row in csv.DictReader(handle)}


def parse(answer: str) -> tuple[int, str] | None:
    """'2 strong python fit' -> (2, 'strong python fit'). Anything else is None."""
    head, _, note = answer.strip().partition(" ")
    if head in {"0", "1", "2"}:
        return int(head), note.strip()
    return None


def main(argv: list[str] | None = None) -> None:
    from app.matching.posting import load_postings

    parser = argparse.ArgumentParser(description="Label the evaluation pool.")
    parser.add_argument("--labeller", required=True, choices=["salim", "rafael"])
    args = parser.parse_args(argv)
    out = LABELS / f"{args.labeller}.csv"
    profiles = {profile["student_id"]: profile for profile in load_profiles()}
    postings = {posting.id: posting for posting in load_postings()}
    with POOL.open(encoding="utf-8") as handle:
        pairs = [(row["profile_id"], row["posting_id"]) for row in csv.DictReader(handle)]
    seen = done(out)
    todo = [pair for pair in pairs if pair not in seen]
    print(f"{len(pairs) - len(todo)} of {len(pairs)} done. Guide: evaluation/LABELLING_GUIDE.md")
    new_file = not out.exists()
    with out.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if new_file:
            writer.writerow(["profile_id", "posting_id", "label", "note"])
        for index, (profile_id, posting_id) in enumerate(todo, start=1):
            profile, posting = profiles[profile_id], postings[posting_id]
            print("\n" + "=" * 70)
            print(f"[{index}/{len(todo)}] PROFILE {profile_id}: {profile['summary']}")
            print(f"  wants: {profile['wants']['field']}, in {profile['wants']['city']}")
            print("  skills: " + ", ".join(f"{s['name']} ({s['level'] or '?'})" for s in profile["skills"]))
            for item in profile["projects"] + profile["experience"]:
                print("  - " + item["excerpt"])
            print(f"\nPOSTING: {posting.title} at {posting.company}, {posting.city} ({posting.type})")
            print("  requires: " + ", ".join(posting.requirements))
            print(textwrap.fill(posting.description, width=70, initial_indent="  ", subsequent_indent="  "))
            while True:
                answer = input("\nlabel 0/1/2 [note], s skip, q quit > ")
                if answer.strip() in {"q", "s"}:
                    break
                parsed = parse(answer)
                if parsed:
                    writer.writerow([profile_id, posting_id, parsed[0], parsed[1]])
                    handle.flush()
                    break
                print("Type 0, 1 or 2, then an optional note.")
            if answer.strip() == "q":
                break


if __name__ == "__main__":
    main()
