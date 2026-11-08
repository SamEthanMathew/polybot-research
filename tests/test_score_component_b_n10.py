"""Component B pooled n = 10 extension scoring rule on deterministic fixtures."""

import importlib.util
import json
from pathlib import Path

import pytest

pytest.importorskip("scipy")
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_component_b_n10", ROOT / "tools" / "score_component_b_n10.py")
score_n10 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score_n10)

WR = 49815
SHA = score_n10.FAMILIES_SHA256


def archived(frames, seed, insert=True, stone_gain=0, sha=SHA):
    trajectory, final = [{"ticks": 0, "frames": WR}], "human-1"
    if stone_gain:
        trajectory.append({"ticks": 100, "frames": WR - stone_gain, "ref_frames": WR, "lap_id": "s",
                           "parent": "human-1", "pass": {"lap_id": "s", "kind": "switch", "elite_frames": 50000,
                                                         "elite_source": "human"}})
        final = "s"
    return {"seed": seed, "final_verification": {"replay_frames": frames, "ok": True}, "ticks": 3_000_000_000,
            "wall_s": 1.0, "trajectory": trajectory,
            "stats": {"switch_passes": 4, "switch_finished": 2, "switch_faster": 1, "switch_ticks": 600_000_000,
                      "trace_ticks": 3_000_000},
            "archive": {"insert": insert, "families_sha256": sha, "final_lap_id": final, "final_labels": [0],
                        "base_labels": [0], "cells": [{"source": "human"}]}}


def control(frames):
    return {"final_verification": {"replay_frames": frames, "ok": True}, "wall_s": 1.0,
            "trajectory": [{"ticks": 5, "frames": frames}]}


def write(tmp_path, m1, b, human=None, stones=None):
    dirs = {k: tmp_path / k for k in ("new", "study_b", "study_m1", "p4b")}
    for d in dirs.values():
        d.mkdir()
    human = human or [49750] * 10
    stones = stones or {}
    for i, seed in enumerate(score_n10.SEEDS):
        fresh = seed in score_n10.NEW_SEEDS
        (dirs["study_m1"] / f"m1-c128-seed{seed}.json" if fresh else dirs["p4b"] / f"m1-seed{seed}.json").write_text(
            json.dumps(control(m1[i])))
        out = dirs["new"] if fresh else dirs["study_b"]
        (out / f"m1-b-seed{seed}.json").write_text(json.dumps(archived(b[i], seed, stone_gain=stones.get(i, 0))))
        (out / f"m1-b-human-seed{seed}.json").write_text(json.dumps(archived(human[i], seed, insert=False)))
    return dirs["new"], dirs["study_b"], dirs["study_m1"], dirs["p4b"]


M1 = [49740] * 10


def test_primary_needs_eight_of_ten_and_p_below_005(tmp_path):
    b = [49730 - i for i in range(8)] + [49750, 49750]
    result = score_n10.score(*write(tmp_path, M1, b))
    primary = result["primary_b_vs_m1_n10"]
    assert (primary["faster"], primary["pairs"]) == (8, 10)
    assert primary["median_diff_ms"] > 0
    assert primary["wilcoxon_p"] < 0.05
    assert primary["pass"]


def test_seven_of_ten_fails_even_with_large_gains(tmp_path):
    b = [49700] * 7 + [49750] * 3
    assert not score_n10.score(*write(tmp_path, M1, b))["primary_b_vs_m1_n10"]["pass"]


def test_eight_of_ten_with_p_not_below_005_fails(tmp_path):
    b = [49739] * 8 + [49790, 49790]
    primary = score_n10.score(*write(tmp_path, M1, b))["primary_b_vs_m1_n10"]
    assert primary["faster"] == 8 and primary["median_diff_ms"] > 0
    assert primary["wilcoxon_p"] >= 0.05
    assert not primary["pass"]


def test_fresh_seed_secondary_uses_seeds_2_to_6_only(tmp_path):
    b = [49730, 49730, 49730, 49730, 49750] + [49750] * 5
    result = score_n10.score(*write(tmp_path, M1, b))
    fresh = result["secondary_fresh_seeds_2_6"]
    assert (fresh["faster"], fresh["pairs"], fresh["pass"]) == (4, 5, True)
    assert not result["primary_b_vs_m1_n10"]["pass"]


def test_stones_need_six_of_ten_and_a_passing_primary(tmp_path):
    b = [49720] * 10
    six = {i: 10 for i in range(6)}
    result = score_n10.score(*write(tmp_path, M1, b, stones=six))
    assert result["stepping_stones"]["seeds_reaching"] == 6
    assert result["stepping_stones"]["contribute"]
    five = {i: 10 for i in range(5)} | {5: 9}
    tmp = tmp_path / "five"
    tmp.mkdir()
    result = score_n10.score(*write(tmp, M1, b, stones=five))
    assert result["stepping_stones"]["seeds_reaching"] == 5
    assert not result["stepping_stones"]["contribute"]
    tmp = tmp_path / "failed"
    tmp.mkdir()
    result = score_n10.score(*write(tmp, M1, [49720] * 7 + [49750] * 3, stones={i: 50 for i in range(10)}))
    assert not result["stepping_stones"]["contribute"]


def test_b_vs_human_is_pooled_and_reported(tmp_path):
    result = score_n10.score(*write(tmp_path, M1, [49720] * 10, human=[49730] * 10))
    row = result["secondary_b_vs_b_human_n10"]
    assert (row["faster"], row["pairs"], row["role"]) == (10, 10, "reported")
    assert "pass" not in row


def test_wrong_families_seed_or_arm_is_refused(tmp_path):
    new, study_b, study_m1, p4b = write(tmp_path, M1, [49720] * 10)
    path = new / "m1-b-seed3.json"
    original = path.read_text()
    report = json.loads(original)
    report["archive"]["families_sha256"] = "other"
    path.write_text(json.dumps(report))
    with pytest.raises(ValueError, match="families"):
        score_n10.score(new, study_b, study_m1, p4b)
    report = json.loads(original)
    report["seed"] = 4
    path.write_text(json.dumps(report))
    with pytest.raises(ValueError, match="seed mismatch"):
        score_n10.score(new, study_b, study_m1, p4b)
    report = json.loads(original)
    report["archive"]["insert"] = False
    path.write_text(json.dumps(report))
    with pytest.raises(ValueError, match="insertion"):
        score_n10.score(new, study_b, study_m1, p4b)
    report = json.loads(original)
    report["final_verification"]["ok"] = False
    path.write_text(json.dumps(report))
    with pytest.raises(ValueError, match="verification"):
        score_n10.score(new, study_b, study_m1, p4b)
