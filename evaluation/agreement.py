"""Agreement between the two labellers (#32): quadratic weighted Cohen's kappa.

    python -m evaluation.agreement      # reads labels/salim.csv and labels/rafael.csv

Prints kappa overall and per profile, and writes labels/disagreements.csv: the pairs to
talk through before writing labels/final.csv with a resolved_by note.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

LABELS = Path(__file__).parent / "labels"
CATEGORIES = (0, 1, 2)


def weighted_kappa(first: list[int], second: list[int]) -> float:
    """Quadratic weighted kappa for labels 0..2. 1 is perfect, 0 is chance level."""
    if len(first) != len(second) or not first:
        raise ValueError("need two label lists of the same, non-zero length")
    size = len(CATEGORIES)
    total = len(first)
    observed = [[0.0] * size for _ in range(size)]
    for a, b in zip(first, second, strict=True):
        observed[a][b] += 1
    rows = [sum(observed[i]) for i in range(size)]
    cols = [sum(observed[i][j] for i in range(size)) for j in range(size)]

    def weight(i: int, j: int) -> float:
        return (i - j) ** 2 / (size - 1) ** 2

    seen = sum(weight(i, j) * observed[i][j] for i in range(size) for j in range(size))
    expected = sum(weight(i, j) * rows[i] * cols[j] / total for i in range(size) for j in range(size))
    if expected == 0:
        return 1.0
    return 1 - seen / expected


def read(path: Path) -> dict[tuple[str, str], int]:
    with path.open(encoding="utf-8") as handle:
        return {(row["profile_id"], row["posting_id"]): int(row["label"]) for row in csv.DictReader(handle)}


def main() -> None:
    a, b = read(LABELS / "salim.csv"), read(LABELS / "rafael.csv")
    shared = sorted(set(a) & set(b))
    if not shared:
        raise SystemExit("No pair is labelled by both people yet.")
    print(f"pairs labelled by both: {len(shared)}")
    print(f"overall weighted kappa: {weighted_kappa([a[k] for k in shared], [b[k] for k in shared]):.3f}")
    per_profile: dict[str, list] = defaultdict(list)
    for key in shared:
        per_profile[key[0]].append(key)
    for profile_id, keys in sorted(per_profile.items()):
        first, second = [a[k] for k in keys], [b[k] for k in keys]
        value = weighted_kappa(first, second) if len(set(first + second)) > 1 else 1.0
        print(f"  {profile_id}: {value:.3f} ({len(keys)} pairs)")
    with (LABELS / "disagreements.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["profile_id", "posting_id", "salim", "rafael"])
        for key in shared:
            if a[key] != b[key]:
                writer.writerow([*key, a[key], b[key]])
    print("disagreements written to evaluation/labels/disagreements.csv")


if __name__ == "__main__":
    main()
