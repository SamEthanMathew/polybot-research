"""Synthetic cases for the frozen penalty statistics. No measured outcomes."""

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

# The portable archive can be tested without installing a tools package.
path = Path(__file__).resolve().parents[1] / "tools/acg_penalty_stats.py"
spec = importlib.util.spec_from_file_location("acg_penalty_stats", path)
stats = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stats)
TRACKS, dev_interval, transfer_stats = stats.TRACKS, stats.dev_interval, stats.transfer_stats


def panel(totals):
    # One difference per track carries the sum. The other four are ties.
    return {t: [v, 0, 0, 0, 0] for t, v in zip(TRACKS, totals, strict=True)}


@pytest.mark.parametrize(("last", "extreme", "decision"), [
    (-1, 24, "advantage"),  # One loss of the same magnitude as each of ten wins.
    (-2, 114, "unresolved"),  # Same signs, twice the loss.
])
def test_exact_track_test_uses_magnitude_and_includes_boundary(last, extreme, decision):
    totals = [1] * 10 + [last]
    out = transfer_stats(panel(totals))
    assert out["mean_ms"] == sum(totals) / 55
    assert out["sign_flip"] == dict(extreme=extreme, assignments=2048, p=extreme / 2048,
                                    nonzero_tracks=11, minimum_p=2 / 2048)
    assert out["decision"] == decision
    assert (out["wins"], out["ties"], out["losses"]) == (10, 44, 1)
    assert (out["track_wins"], out["track_ties"], out["track_losses"]) == (10, 0, 1)
    assert out["leave_one_out_ms"][TRACKS[-1]] == 10 / 50
    assert out["leave_one_out_range_ms"] == [(9 + last) / 50, 10 / 50]
    reversed_out = transfer_stats(panel([-x for x in totals]))
    assert reversed_out["sign_flip"] == out["sign_flip"]
    assert reversed_out["decision"] == ("reversal" if decision == "advantage" else "unresolved")


@pytest.mark.parametrize(("nonzero", "extreme"), [(0, 2048), (5, 128), (6, 64)])
def test_zero_tracks_stay_in_denominator_and_assignment_count(nonzero, extreme):
    data = panel([3] * nonzero + [0] * (11 - nonzero))
    data[TRACKS[-1]] = [7, -7, 0, 0, 0]  # A zero track mean can contain nonzero pairs.
    out = transfer_stats(data)
    test = out["sign_flip"]
    assert (test["nonzero_tracks"], test["extreme"], test["assignments"]) == (nonzero, extreme, 2048)
    assert test["p"] == test["minimum_p"] == extreme / 2048
    assert out["mean_ms"] == 3 * nonzero / 55
    assert out["decision"] == ("advantage" if nonzero == 6 else "unresolved")


def test_fixed_tracks_resample_pairs_and_keep_two_distinct_medians():
    data = {t: [-2, -1, 0, 1, 17] for t in TRACKS}
    result = transfer_stats(data)
    assert result["pairs"] == 55 and result["ties"] == 11
    assert result["mean_ms"] == result["median_track_ms"] == 3
    assert result["median_ms"] == 0
    row = result["tracks"][TRACKS[0]]
    assert row["differences_ms"] == data[TRACKS[0]]
    assert (row["wins"], row["ties"], row["losses"]) == (2, 1, 2)
    assert row["mean_ci95_ms"] == [-1.2, 10.2] and row["median_ci95_ms"] == [-2, 17]
    assert result["within_track_ci95_ms"] == dict(mean=[68 / 55, 271 / 55], median=[-1, 1], median_track=[-.2, 6])
    assert result["whole_track_ci95_ms"] == dict(mean=[3, 3], median=[0, 0], median_track=[3, 3])
    assert result["bootstrap"] == dict(seed=0, resamples=20_000)


def test_bootstrap_draw_order_and_json_output():
    data = dict(zip(TRACKS, np.arange(-27, 28).reshape(11, 5), strict=True))
    result = transfer_stats(dict(reversed(list(data.items()))))
    assert result == transfer_stats(data)
    assert tuple(result["tracks"]) == TRACKS
    assert result["within_track_ci95_ms"] == dict(mean=[-20 / 55, 20 / 55], median=[-2, 2], median_track=[-1.2, 1.2])
    assert result["whole_track_ci95_ms"] == dict(mean=[-100 / 11, 105 / 11], median=[-14, 15], median_track=[-15, 15])
    assert json.loads(json.dumps(result, allow_nan=False)) == result


def test_development_draws_one_common_seed_block_across_all_tracks():
    v = np.array([-2, -1, 0, 1, 17])
    # All column means are 0.25. Independent seed draws by track would vary.
    x = np.vstack([v, v, -v, -v, 0 * v]) + .25
    assert dev_interval(x) == dict(mean_ms=.25, seed_means_ms=[.25] * 5, ci95_ms=[.25, .25])
    varied = dev_interval(np.tile(v, (5, 1)))
    assert varied == dict(mean_ms=3, seed_means_ms=v.tolist(), ci95_ms=[-1.2, 10.2])
    assert json.loads(json.dumps(varied, allow_nan=False)) == varied


def test_complete_named_panel_required():
    data = panel(range(11))
    data.pop(TRACKS[0])
    with pytest.raises(ValueError, match="eleven"):
        transfer_stats(data)
    data["summer-4"] = [1] * 5
    with pytest.raises(ValueError, match="eleven"):
        transfer_stats(data)


@pytest.mark.parametrize("bad", [[0] * 4, [0] * 6, [0, 1, -1, 3, True], [0, 0, 1, -2, 1.0], [None] * 5])
def test_transfer_requires_integer_pairs(bad):
    data = panel(range(11))
    data[TRACKS[0]] = bad
    with pytest.raises(ValueError, match="five integer"):
        transfer_stats(data)


@pytest.mark.parametrize("bad", [np.zeros((5, 4)), np.zeros((6, 5)), np.full((5, 5), np.nan), np.eye(5, dtype=bool)])
def test_development_shape_or_nonfinite_values_rejected(bad):
    with pytest.raises(ValueError, match="five tracks"):
        dev_interval(bad)
