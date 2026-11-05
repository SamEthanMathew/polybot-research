"""P4b scoring rule on deterministic fixtures."""

import importlib.util
import json
from pathlib import Path

import pytest

pytest.importorskip("scipy")
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_p4b", ROOT / "tools" / "score_p4b.py")
score_p4b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score_p4b)


def test_ticks_to_reach_returns_first_crossing_or_none():
    trajectory = [{"ticks": 0, "frames": 49815}, {"ticks": 10, "frames": 49770}, {"ticks": 20, "frames": 49760}]
    assert score_p4b.ticks_to_reach(trajectory, 49765) == 20
    assert score_p4b.ticks_to_reach(trajectory, 49770) == 10
    assert score_p4b.ticks_to_reach(trajectory, 49700) is None


def test_compare_needs_four_of_five_and_positive_median():
    assert score_p4b.compare([1, 1, 1, 1, 9], [2, 2, 2, 2, 2])["pass"] is True
    assert score_p4b.compare([1, 1, 1, 9, 9], [2, 2, 2, 2, 2])["pass"] is False
    all_faster = score_p4b.compare([1, 1, 1, 1, 1], [2, 3, 4, 5, 6])
    assert all_faster["median_diff_ms"] == 3
    assert all_faster["wilcoxon_p"] == pytest.approx(0.0625)


def test_compare_handles_all_ties():
    result = score_p4b.compare([5] * 5, [5] * 5)
    assert (result["pass"], result["wilcoxon_p"]) == (False, 1.0)


def test_median_ticks_ranks_censored_runs_last():
    assert score_p4b.median_ticks([1, 2, 3, None, None]) == {"value": 3.0, "censored": 2}
    assert score_p4b.median_ticks([1, 2, None, None, None]) == {"value": None, "censored": 3}


def _report(frames, ok=True):
    return {"final_verification": {"ok": ok, "replay_frames": frames}, "wall_s": 1.0, "stats": {},
            "trajectory": [{"ticks": 0, "frames": 49815}, {"ticks": 5, "frames": frames}]}


def test_score_refuses_a_failed_verification(tmp_path):
    for arm in score_p4b.ARMS:
        for seed in score_p4b.SEEDS:
            (tmp_path / f"{arm}-seed{seed}.json").write_text(json.dumps(_report(49730, ok=arm != "m1-small")))
    with pytest.raises(ValueError, match="failed verification"):
        score_p4b.score(tmp_path)


def test_score_reports_the_primary_comparison_first(tmp_path):
    for arm in score_p4b.ARMS:
        for seed in score_p4b.SEEDS:
            frames = 49720 if arm == "m1-pi" else 49730
            (tmp_path / f"{arm}-seed{seed}.json").write_text(json.dumps(_report(frames)))
    result = score_p4b.score(tmp_path)
    primary = result["comparisons"][0]
    assert (primary["arm"], primary["ref"], primary["role"], primary["pass"]) == ("m1-pi", "m1", "primary", True)
