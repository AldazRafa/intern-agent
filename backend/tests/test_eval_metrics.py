"""Matching metrics (#23) against values worked out by hand."""

import math

import pytest

from evaluation.metrics import (
    ndcg_at_k,
    paired_bootstrap,
    precision_at_k,
    reciprocal_rank,
)

LABELS = {"a": 2, "b": 0, "c": 1, "d": 2}


def test_precision_counts_partial_and_good_fits() -> None:
    assert precision_at_k(["a", "b", "c", "x", "y"], LABELS, 5) == pytest.approx(2 / 5)
    assert precision_at_k(["b", "x"], LABELS, 5) == 0


def test_reciprocal_rank_is_one_over_the_first_relevant_position() -> None:
    assert reciprocal_rank(["b", "x", "c"], LABELS) == pytest.approx(1 / 3)
    assert reciprocal_rank(["b", "x"], LABELS) == 0


def test_ndcg_by_hand() -> None:
    # Gains 2^g - 1: a=3, b=0, c=1. DCG = 3/log2(2) + 0/log2(3) + 1/log2(4) = 3 + 0.5 = 3.5.
    # Ideal order d, a, c: 3/1 + 3/log2(3) + 1/2.
    ideal = 3 + 3 / math.log2(3) + 0.5
    assert ndcg_at_k(["a", "b", "c"], LABELS, 10) == pytest.approx(3.5 / ideal)
    assert ndcg_at_k(["d", "a", "c"], LABELS, 10) == pytest.approx(1.0)
    assert ndcg_at_k(["a"], {}, 10) == 0


def test_bootstrap_sees_a_clear_win_and_no_difference() -> None:
    diff, low, high, p = paired_bootstrap([0.9] * 10, [0.5] * 10)
    assert diff == pytest.approx(0.4) and low == pytest.approx(0.4) and high == pytest.approx(0.4) and p == 0
    _diff, low, high, p = paired_bootstrap([0.5, 0.6, 0.4, 0.5], [0.5, 0.4, 0.6, 0.5])
    assert low <= 0 <= high and p > 0.2
