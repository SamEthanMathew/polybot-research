"""A terminal score, a crossing and a strict gain are different observations."""

import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
try:
    progress = importlib.import_module("acg_progress_analysis")
finally:
    sys.path.pop(0)


def test_zero_and_late_crossings_are_distinct_from_missing():
    assert progress.tally(iter([20, 1, -1, -1, 0, None])) == dict(ahead=2, behind=2, tied=1, missing=1)


def test_matched_clock_and_speed_penalty():
    boundary = dict(u=2000, angle=30, distance=2, deficit=0.25, score=9998)
    assert progress.check_match(boundary, 1993, 10000) == 2
    assert progress.check_match(None, 1993, 10000) is None
    for field, value in [("score", 9997), ("distance", 2.01), ("angle", 31), ("deficit", -1), ("u", 0)]:
        with pytest.raises(AssertionError):
            progress.check_match({**boundary, field: value}, 1993, 10000)


def test_match_can_return_without_a_win():
    rows = []
    for gains in [[10, None, 7], [-2, 4, 0], [0, -8, None]]:
        row = dict(next_lead_ms=-10, gain_ms=None)
        for offset, gain in zip(progress.CUTS, gains, strict=True):
            row[f"gain_{offset}_ms"] = gain
            row[f"changed_{offset}"] = offset // 10
            row[f"match_{offset}"] = gain is not None
        rows.append(row)
    observed = progress.counts(rows)
    assert observed["n"] == 3
    assert observed["snapshots"] == {
        "0": dict(eligible=3, projected=1, identical=3),
        "1000": dict(eligible=2, projected=1, identical=0),
        "3000": dict(eligible=2, projected=1, identical=0),
    }
    assert observed["next_checkpoint"]["behind"] == observed["finish"]["missing"] == 3
