"""Build the blind labelling pool (#32).

For every profile: the top 10 of every system, plus 5 random other postings, shuffled.
The file has no system names, so labellers cannot tell where a posting came from.

    python -m evaluation.pool            # writes evaluation/labels/pool.csv
"""

from __future__ import annotations

import csv
import random
from pathlib import Path

from evaluation.profiles import load_profiles, passport
from evaluation.systems import SYSTEMS, rank

TOP = 10
RANDOM_EXTRA = 5
SEED = 32
POOL = Path(__file__).parent / "labels" / "pool.csv"


def pool_for(rankings: dict[str, list[str]], all_ids: list[str], rng: random.Random) -> list[str]:
    """Union of every system's top 10, plus up to 5 random others, in a shuffled order."""
    chosen: list[str] = []
    for ids in rankings.values():
        for posting_id in ids[:TOP]:
            if posting_id not in chosen:
                chosen.append(posting_id)
    rest = sorted(set(all_ids) - set(chosen))
    chosen += rng.sample(rest, min(RANDOM_EXTRA, len(rest)))
    rng.shuffle(chosen)
    return chosen


def main() -> None:
    from app.matching.posting import load_postings

    all_ids = [posting.id for posting in load_postings()]
    rng = random.Random(SEED)
    rows = []
    for profile in load_profiles():
        rankings = {system: rank(system, passport(profile)) for system in SYSTEMS}
        rows += [(profile["student_id"], posting_id) for posting_id in pool_for(rankings, all_ids, rng)]
    POOL.parent.mkdir(parents=True, exist_ok=True)
    with POOL.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["profile_id", "posting_id"])
        writer.writerows(rows)
    print(f"{len(rows)} pairs for {len({row[0] for row in rows})} profiles -> {POOL}")


if __name__ == "__main__":
    main()
