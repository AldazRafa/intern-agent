"""Ranking metrics against graded labels 0/1/2 (#23).

A posting with no label counts as 0. "Relevant" means label 1 or 2 for precision and MRR.
NDCG uses the grade itself as gain (2^label - 1), so a good fit counts three times a partial fit.
"""

from __future__ import annotations

import math
import random
import statistics


def precision_at_k(ranked: list[str], labels: dict[str, int], k: int = 5) -> float:
    return sum(1 for item in ranked[:k] if labels.get(item, 0) >= 1) / k


def reciprocal_rank(ranked: list[str], labels: dict[str, int]) -> float:
    for position, item in enumerate(ranked, start=1):
        if labels.get(item, 0) >= 1:
            return 1 / position
    return 0.0


def ndcg_at_k(ranked: list[str], labels: dict[str, int], k: int = 10) -> float:
    def dcg(grades: list[int]) -> float:
        return sum((2**grade - 1) / math.log2(position + 1) for position, grade in enumerate(grades, start=1))

    ideal = dcg(sorted(labels.values(), reverse=True)[:k])
    if ideal == 0:
        return 0.0
    return dcg([labels.get(item, 0) for item in ranked[:k]]) / ideal


def mean_std(values: list[float]) -> tuple[float, float]:
    return statistics.mean(values), statistics.stdev(values) if len(values) > 1 else 0.0


def paired_bootstrap(a: list[float], b: list[float], *, rounds: int = 10_000, seed: int = 23) -> tuple[float, float, float, float]:
    """Mean of a - b, its 95% interval, and the share of resamples where a is not better than b."""
    if len(a) != len(b) or not a:
        raise ValueError("need two paired lists of the same, non-zero length")
    diffs = [x - y for x, y in zip(a, b, strict=True)]
    rng = random.Random(seed)
    means = sorted(statistics.mean(rng.choices(diffs, k=len(diffs))) for _ in range(rounds))
    low, high = means[int(0.025 * rounds)], means[int(0.975 * rounds) - 1]
    p_not_better = sum(1 for value in means if value <= 0) / rounds
    return statistics.mean(diffs), low, high, p_not_better
