"""Checks of ranking sensitivity to a single change of timestamp, using artificial observations."""

import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
try:
    analysis = importlib.import_module("acg_refined_analysis")
finally:
    sys.path.pop(0)


def pool():
    p = "5" * 64
    once = dict(
        prefix_sha256=p,
        first_split=0,
        decisions=[dict(winners=[0, 1], choices=[0, 1])],
    )
    measured = dict(
        prefix_sha256=p,
        first_ms=0,
        scores=[[0, 0], [1, -0.2], [0.8, -0.15]] + [[2, 2]] * 126,
    )
    timing = dict(prefix_sha256=p, classes=list(range(129)), shifts=[0, -0.4, 0.2] + [0] * 126, refined_winners=[0, 2])
    return once, measured, timing


def test_reversal_does_not_mean_the_alternative_wins_the_whole_pool():
    once, measured, timing = pool()
    choice, tied = analysis.original_choice(once, measured, timing)
    assert not tied and choice == {"choice": 2, "index": 2, "changed": True}
    timing["refined_winners"][1] = 0
    with pytest.raises(AssertionError):
        analysis.original_choice(once, measured, timing)


def test_equal_scores_only_count_distinct_actions():
    once, measured, timing = pool()
    measured["scores"][2][1] = -0.2
    choice, tied = analysis.original_choice(once, measured, timing)
    assert choice["changed"] and tied
    timing["classes"][2] = 1
    choice, tied = analysis.original_choice(once, measured, timing)
    assert not choice["changed"] and not tied


def test_new_and_lost_gains_are_paired_with_the_original_stream():
    def trial(seed, a, b, c):
        def row(finish):
            return dict(track="test", seed=seed, worker=0, first_split=0, base_ms=5000, ticks=12345, finish_ms=finish)

        return analysis.paired(row(a), row(b), row(c), b != c, False)

    data = [
        trial(1, None, 4997, None),
        trial(2, 5100, 5000, 4996),
        trial(3, None, 4999, 4999),
        trial(4, 4990, 5100, 5101),
    ]
    result = analysis.describe(data)
    assert result["wins_in_common"] == 1 and result["different_finish_or_failure"] == 3
    assert result["different_retained_time"] == 2
    assert result["refined_vs_once"]["mean_ms"] == 0.25
    assert result["refined_vs_standard"]["sum_ms"] == -5
    assert result["refined"]["improved"] == 2 and result["refined"]["finished"] == 3
    assert analysis.describe([])["refined_vs_once"]["mean_ms"] is None
