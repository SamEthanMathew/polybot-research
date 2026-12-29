"""Validation of continuous penalty weighting from synthetic candidate costs."""

import importlib
import random
import sys
from fractions import Fraction
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
try:
    weights = importlib.import_module("acg_weight_analysis")
finally:
    sys.path.pop(0)


def test_full_penalty_switches_via_intermediate_choice():
    # Lines 8w, 2+2w and 3.5 win in turn. A duplicate has no independent effect.
    scale, terms = weights.lines([[8, 0], [4, 2], [3.5, 3.5], [3.5, 3.5], [None, None]])
    c = weights.choice(terms, [0, 1, 2, 2, 4])
    assert c["positive_intervals"] == 3 and c["other_choices"] == 1
    assert c["first_change"] == 1 / 3 and c["last_change"] == 0.75
    assert c["at_0.50"] == c["at_0.75"] == "other"
    assert c["relaxed_margin"] == 2 * scale and c["standard_margin"] == scale / 2


def test_zero_width_tie_wins_at_boundary_only():
    # Index 0 is best on the midpoint tie alone. Leave it out of interval counts.
    _, lines = weights.lines([[1, 0], [1.5, -0.5], [0.5, 0.5]])
    result = weights.choice(lines, [0, 1, 2])
    assert result["at_0.50"] == "other" and not result["other_choices"]
    assert result["first_change"] == result["last_change"] == 0.5
    assert result["positive_intervals"] == 2


def test_duplicate_actions_compete_only_against_different_inputs():
    _, lines = weights.lines([[9, 0], [6, 0], [6, 0], [1, 1]])
    result = weights.choice(lines, [0, 0, 0, 3])
    assert result["relaxed_margin"] == 1 and result["duplicate_score_conflicts"] == 1
    assert result["first_change"] == result["last_change"] == 1 / 6
    result = weights.choice(lines, [0, 1, 1, 3])
    assert result["relaxed_margin"] == result["first_change"] == 0
    assert result["other_choices"] == 1


def test_small_exact_envelopes_against_all_pairwise_intersections():
    random_data = random.Random(43)
    for _ in range(90):
        scores = []
        for _ in range(12):
            k = random_data.randrange(-100, 101) / 8
            scores.append((k + random_data.randrange(0, 25), k))
        _, lines = weights.lines(scores)
        points = {Fraction(0), Fraction(1)}
        for (a, u, _), (b, v, _) in combinations(lines, 2):
            if u != v:
                intersect = Fraction(b - a, u - v)
                if 0 < intersect < 1:
                    points.add(intersect)
        points = sorted(points)
        envelope = weights.envelope(lines)
        for start, end in zip(points, points[1:], strict=False):
            mid = (start + end) / 2
            [chosen] = [i for lo, hi, i in envelope if lo < mid < hi]
            brute = min(
                range(len(scores)),
                key=lambda i: Fraction(scores[i][1]) * (1 - mid) + Fraction(scores[i][0]) * mid,
            )
            assert chosen == brute
