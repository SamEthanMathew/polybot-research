"""E2 scoring rule on deterministic fixtures."""

import importlib.util
import json
from pathlib import Path

import pytest

pytest.importorskip("scipy")
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_e2", ROOT / "tools" / "score_e2.py")
score_e2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score_e2)

SMALL = {"shift_ms": 5, "flip_ms": [5, 20]}


def run(frames, params=None, ok=True, base_position=1):
    return {"final_verification": {"replay_frames": frames, "ok": ok}, "params": params or {},
            "base_position": base_position, "ticks": 3_000_000_000, "wall_s": 1.0,
            "trajectory": [{"ticks": 0, "frames": 49815}, {"ticks": 100, "frames": frames}]}


def write(directory, m1, small, **kwargs):
    study = directory / "study"
    e2 = directory / "e2"
    study.mkdir()
    e2.mkdir()
    for i, seed in enumerate(score_e2.SEEDS):
        (study / f"m1-c128-seed{seed}.json").write_text(json.dumps(run(m1[i])))
        (study / f"a0-seed{seed}.json").write_text(json.dumps(run(49780)))
        (e2 / f"e2-small-seed{seed}.json").write_text(json.dumps(run(small[i], kwargs.get("params", SMALL),
                                                                     kwargs.get("ok", True),
                                                                     kwargs.get("base_position", 1))))
    return e2, study


def test_m1_faster_on_four_seeds_passes(tmp_path):
    e2, study = write(tmp_path, [49730, 49730, 49730, 49730, 49770], [49740, 49740, 49740, 49740, 49760])
    primary = score_e2.score(e2, study)["primary_m1_vs_small"]
    assert primary["faster"] == 4
    assert primary["median_diff_ms"] == 10
    assert primary["pass"] is True


def test_small_edit_bruteforce_matching_m1_fails(tmp_path):
    e2, study = write(tmp_path, [49730, 49730, 49730, 49770, 49770], [49740, 49740, 49740, 49760, 49760])
    assert score_e2.score(e2, study)["primary_m1_vs_small"]["pass"] is False


def test_a_run_with_the_wrong_operators_is_refused(tmp_path):
    e2, study = write(tmp_path, [49730] * 5, [49740] * 5, params={"shift_ms": 20, "flip_ms": [5, 100]})
    with pytest.raises(ValueError, match="small-edit"):
        score_e2.score(e2, study)


def test_a_run_from_another_base_lap_is_refused(tmp_path):
    e2, study = write(tmp_path, [49730] * 5, [49740] * 5, base_position=2)
    with pytest.raises(ValueError, match="base lap"):
        score_e2.score(e2, study)


def test_an_unverified_run_is_refused(tmp_path):
    e2, study = write(tmp_path, [49730] * 5, [49740] * 5, ok=False)
    with pytest.raises(ValueError, match="verification"):
        score_e2.score(e2, study)
