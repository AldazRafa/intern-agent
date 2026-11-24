"""Labelling tools for #32: the pool, the label parser and the agreement measure."""

import random

import pytest

from evaluation.agreement import weighted_kappa
from evaluation.label import parse
from evaluation.pool import pool_for
from evaluation.profiles import load_profiles, passport


def test_ten_fictional_profiles_that_the_systems_can_read() -> None:
    profiles = load_profiles()
    assert len(profiles) >= 10
    assert all(profile["fictional"] for profile in profiles)
    assert {profile["language"] for profile in profiles} == {"en", "nl"}
    for profile in profiles:
        assert passport(profile).skills


def test_the_pool_has_every_systems_top_ten_and_hides_where_it_came_from() -> None:
    all_ids = [f"p{n:02d}" for n in range(30)]
    rankings = {"a": all_ids[:12], "b": all_ids[5:17], "c": list(reversed(all_ids))}
    pool = pool_for(rankings, all_ids, random.Random(1))
    for ids in rankings.values():
        assert set(ids[:10]) <= set(pool)
    assert len(pool) == len(set(pool))
    assert len(pool) == len(set(all_ids[:15]) | set(all_ids[-10:])) + 5
    assert pool != sorted(pool)


def test_kappa_matches_hand_computed_values() -> None:
    assert weighted_kappa([0, 1, 2, 2], [0, 1, 2, 2]) == pytest.approx(1.0)
    # By hand, weight (i-j)^2/4: the two 1-vs-2 pairs give observed 0.25 + 0.25 = 0.5.
    # Both lists hold one 0, one 1, two 2s, so expected = 5.5 / 4 = 1.375. Kappa = 1 - 0.5/1.375.
    assert weighted_kappa([0, 1, 2, 2], [0, 2, 2, 1]) == pytest.approx(1 - 0.5 / 1.375)
    # Opposite ends every time is worse than chance.
    assert weighted_kappa([0, 2, 0, 2], [2, 0, 2, 0]) < 0
    with pytest.raises(ValueError):
        weighted_kappa([0], [0, 1])


def test_the_label_parser_accepts_a_note() -> None:
    assert parse("2 strong python fit") == (2, "strong python fit")
    assert parse("0") == (0, "")
    assert parse("3") is None
    assert parse("yes") is None
