"""Seeds-to-10 (requirements item 8) scoring rule on deterministic fixtures."""

import importlib.util
import json
from pathlib import Path

import pytest

pytest.importorskip("scipy")
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_seeds10", ROOT / "tools" / "score_seeds10.py")
score_seeds10 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score_seeds10)

M1_PARAMS = {"segment": 1000, "horizon": 3000, "metrePenaltyMs": 100, "speedPenaltyMs": 20, "headingPenaltyMs": 5,
             "start": "frame0", "candidates": 128}
A0_PARAMS = {"window_ms": [100, 1500], "shift_ms": 20}


def run(seed, frames, params, ok=True, base_position=1):
    return {"seed": seed, "final_verification": {"replay_frames": frames, "ok": ok}, "params": params,
            "base_position": base_position, "base_frames": 49815, "ticks": 3_000_000_000, "wall_s": 1.0,
            "trajectory": [{"ticks": 0, "frames": 49815}, {"ticks": 100, "frames": frames}]}


def write(tmp, m1, a0, new_a0_params=None, new_m1_extra=None, ok=True):
    dirs = {name: tmp / name for name in ("study", "p4b", "seeds10")}
    for d in dirs.values():
        d.mkdir()
    for i, seed in enumerate(score_seeds10.SEEDS):
        old = seed in score_seeds10.OLD_SEEDS
        m_params = dict(M1_PARAMS) if old else {**M1_PARAMS, "ranker": None, "edit_params": "phase2",
                                                  **(new_m1_extra or {})}
        a_params = A0_PARAMS if old else (new_a0_params or A0_PARAMS)
        m_path = dirs["study"] / f"m1-c128-seed{seed}.json" if old else dirs["p4b"] / f"m1-seed{seed}.json"
        a_path = dirs["study"] / f"a0-seed{seed}.json" if old else dirs["seeds10"] / f"a0-seed{seed}.json"
        m_path.write_text(json.dumps(run(seed, m1[i], m_params)))
        a_path.write_text(json.dumps(run(seed, a0[i], a_params, ok=ok or old)))
    return dirs["seeds10"], dirs["study"], dirs["p4b"]


def test_ten_of_ten_passes_and_new_seeds_scored_separately(tmp_path):
    m1 = [49730 + i for i in range(10)]
    a0 = [49770 + 2 * i for i in range(10)]
    result = score_seeds10.score(*write(tmp_path, m1, a0))
    assert result["primary_m1_vs_a0_n10"]["faster"] == 10
    assert result["primary_m1_vs_a0_n10"]["wilcoxon_p"] < 0.05
    assert result["primary_m1_vs_a0_n10"]["pass"] is True
    assert result["secondary_new_seeds_8_12"]["pairs"] == 5
    assert result["secondary_new_seeds_8_12"]["pass"] is True


def test_seven_of_ten_fails_even_with_positive_median(tmp_path):
    m1 = [49730] * 7 + [49790] * 3
    a0 = [49770] * 10
    primary = score_seeds10.score(*write(tmp_path, m1, a0))["primary_m1_vs_a0_n10"]
    assert primary["faster"] == 7
    assert primary["median_diff_ms"] > 0
    assert primary["pass"] is False


def test_eight_of_ten_with_large_losses_fails_on_wilcoxon(tmp_path):
    m1 = [49769] * 8 + [49870] * 2
    a0 = [49770] * 10
    primary = score_seeds10.score(*write(tmp_path, m1, a0))["primary_m1_vs_a0_n10"]
    assert primary["faster"] == 8
    assert primary["wilcoxon_p"] >= 0.05
    assert primary["pass"] is False


def test_new_a0_with_other_operators_is_refused(tmp_path):
    with pytest.raises(ValueError, match="A0 parameters"):
        score_seeds10.score(*write(tmp_path, [49730] * 10, [49770] * 10, new_a0_params={"shift_ms": 5}))


def test_m1_with_a_ranker_is_refused(tmp_path):
    with pytest.raises(ValueError, match="plain M1"):
        score_seeds10.score(*write(tmp_path, [49730] * 10, [49770] * 10, new_m1_extra={"ranker": "r.json"}))


def test_an_unverified_run_is_refused(tmp_path):
    with pytest.raises(ValueError, match="verification"):
        score_seeds10.score(*write(tmp_path, [49730] * 10, [49770] * 10, ok=False))
