"""Regression checks for the exploratory proximity ledger join."""

import pytest

from tools import acg_proximity_audit as audit


def test_complete_audit_reproduces_independently_checked_table():
    result = audit.calculate()
    loose, tight, very_tight = result["thresholds"]
    assert [loose[k] for k in ("cases", "both", "donor_only", "other_only", "neither")] == [216, 126, 64, 11, 15]
    assert [tight[k] for k in ("cases", "pairs", "both", "donor_only", "other_only", "neither")] == [
        129,
        69,
        90,
        35,
        2,
        2,
    ]
    assert [tight["by_track"][t]["cases"] for t in audit.TRACKS] == [51, 60, 14, 0, 4]
    assert [very_tight[k] for k in ("cases", "pairs", "both", "donor_only", "other_only", "neither")] == [
        7,
        5,
        3,
        3,
        0,
        1,
    ]


def test_duplicate_join_key_is_rejected():
    rows = [{"track": "desert-1", "seed": "7"}, {"track": "desert-1", "seed": "7"}]
    with pytest.raises(ValueError, match="duplicate"):
        audit.unique(rows, ("track", "seed"))


def test_missing_join_key_is_rejected():
    row = dict(track="desert-1", seed="7", worker="0", donor="once", seconds="3")
    with pytest.raises(ValueError, match="unmatched"):
        audit.join([row], [], [], expected=1)
