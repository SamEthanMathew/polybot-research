"""Synthetic checks for the handoff-state diagnostic aggregation."""

import pytest

from tools import acg_handoff_state as audit


def test_group_reports_pair_dependence_and_measured_gaps():
    rows = [
        dict(
            track="desert-1",
            seed=7,
            worker=0,
            same_contacts=1,
            same_checkpoint=1,
            speed_gap_mps=0.1,
            velocity_gap_10ms_mps=0.2,
        ),
        dict(
            track="desert-1",
            seed=7,
            worker=0,
            same_contacts=0,
            same_checkpoint=1,
            speed_gap_mps=0.3,
            velocity_gap_10ms_mps=0.6,
        ),
    ]
    got = audit.group(rows)
    assert got["cases"] == 2
    assert got["pairs"] == 1
    assert got["same_contacts"] == 1
    assert got["same_checkpoint"] == 2
    assert got["speed_gap_mps"]["median"] == pytest.approx(0.2)
    assert got["velocity_gap_10ms_mps"]["median"] == pytest.approx(0.4)
    assert audit.group([])["speed_gap_mps"] is None


def test_duplicate_keys_fail_closed():
    with pytest.raises(ValueError, match="duplicate"):
        audit.unique([{"key": 1}, {"key": 1}], lambda row: row["key"])
