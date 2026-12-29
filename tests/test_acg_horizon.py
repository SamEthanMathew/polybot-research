"""Synthetic cases for the common-clock suffix diagnostic."""

import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
try:
    study = importlib.import_module("acg_horizon_analysis")
finally:
    sys.path.pop(0)


def intervention():
    record = dict(track="example", start="tas", id="run", base=5000, final=4950)
    order = dict(
        h=1000,
        prefix="f" * 64,
        match=dict(u=4040, distance=0.3, angle=5, deficit=0.25, score=4965),
        matched=dict(finish=4950, verified=True, diff=0),
        clock=dict(finish=None, verified=None, diff=10),
        aligned=dict(finish=4945, verified=True, diff=15),
    )
    return record, order


def test_preserve_real_gains_without_counting_an_unchanged_sequence_as_an_edit():
    ticks, row = study.check_cut(*intervention(), 200)
    assert ticks == 4950 + 7000 + 4945
    part = study.summary([row])
    assert part["matched"]["gains"] == part["matched"]["identical_suffix_gains"] == 1
    assert part["matched"]["changed_suffix_gains"] == 0
    assert part["aligned"]["better_than_own"] == part["aligned"]["changed_suffix_gains"] == 1
    assert part["clock"]["finishes"] == 0


def test_missing_lookups_stay_in_the_denominator():
    first, present = intervention()
    _, success = study.check_cut(first, present, 3000)
    second, absent = intervention()
    absent.update(match=None, matched=None, prefix="e" * 64)
    ticks, miss = study.check_cut(second, absent, 3000)
    assert ticks == 7000 + 4945
    part = study.summary([success, miss])
    assert part["matched"]["gain_fraction"] == 0.5
    assert part["misses"] == part["matches"] == 1
    assert part["matched"]["attempts"] == 1
    assert part["aligned"]["attempts"] == 2


def test_same_prefix_can_have_distinct_successful_suffixes():
    _, row = study.check_cut(*intervention(), 200)
    seen = {}
    other = {**row, "run": "other", "matched_different_ticks": 4, "own_ms": 4940}
    study.check_duplicate(seen, row)
    study.check_duplicate(seen, other)
    assert len(seen) == 1
    part = study.summary([row, other])
    assert part["distinct_prefixes"] == part["matched"]["distinct_gains"] == 1
    assert part["matched"]["gains"] == 2
    assert part["matched"]["changed_suffix_gains"] == 1
    with pytest.raises(AssertionError):
        study.check_duplicate(seen, {**other, "matched_finish_ms": 4951})


@pytest.mark.parametrize(
    ("key", "bad"),
    [
        ("match", {"score": 0}),
        ("matched", {"finish": 4949}),
        ("aligned", {"diff": 946}),
        ("clock", {"finish": 7001, "verified": True}),
        ("clock", {"verified": True}),
        ("aligned", {"verified": False}),
    ],
)
def test_reject_inconsistent_measurements(key, bad):
    r, c = intervention()
    c[key].update(bad)
    with pytest.raises(AssertionError):
        study.check_cut(r, c, 200)


def test_unchanged_prefix_includes_changes_starting_exactly_at_the_cut():
    record, order = intervention()
    order["match"].update(u=4000, score=5000, distance=0, angle=0, deficit=0)
    for policy in study.POLICIES:
        order[policy] = dict(finish=5000, verified=True, diff=10)
    ticks, row = study.check_cut(record, order, 4000)
    assert ticks == 15000 and not row["changed_prefix"]
    assert study.summary([row])["clock"]["ties_with_start"] == 1
