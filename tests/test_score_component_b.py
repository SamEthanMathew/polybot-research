"""Component B scoring rule on deterministic fixtures."""

import importlib.util
import json
from pathlib import Path

import pytest

pytest.importorskip("scipy")
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_component_b", ROOT / "tools" / "score_component_b.py")
score_b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score_b)

WR = 49815


def point(lap, parent, ref_frames, frames, kind="ordinary", elite_frames=None, source="human"):
    pass_ = {"lap_id": lap, "kind": kind}
    if kind == "switch":
        pass_.update(elite_frames=elite_frames, elite_source=source)
    return {"ticks": 100, "frames": frames, "ref_frames": ref_frames, "lap_id": lap, "parent": parent, "pass": pass_}


def archived(frames, trajectory=(), insert=True, final=None, labels=(0, 0), sha="f"):
    return {"final_verification": {"replay_frames": frames, "ok": True}, "ticks": 3_000_000_000, "wall_s": 1.0,
            "trajectory": [{"ticks": 0, "frames": WR}, *trajectory],
            "stats": {"switch_passes": 4, "switch_finished": 2, "switch_faster": 1, "switch_ticks": 600_000_000,
                      "trace_ticks": 3_000_000},
            "archive": {"insert": insert, "families_sha256": sha, "final_lap_id": final or "human-1",
                        "final_labels": list(labels), "base_labels": [0, 0],
                        "cells": [{"source": "human"}, {"source": "search"}]}}


def write(tmp_path, m1, b, trajectories=None):
    control, study = tmp_path / "p4b", tmp_path / "study"
    control.mkdir()
    study.mkdir()
    for i, seed in enumerate(score_b.SEEDS):
        (control / f"m1-seed{seed}.json").write_text(json.dumps(
            {"final_verification": {"replay_frames": m1[i], "ok": True}, "wall_s": 1.0,
             "trajectory": [{"ticks": 5, "frames": m1[i]}]}))
        trajectory, final = (trajectories or {}).get(i, ((), None))
        (study / f"m1-b-seed{seed}.json").write_text(json.dumps(archived(b[i], trajectory, final=final)))
        (study / f"m1-b-human-seed{seed}.json").write_text(json.dumps(archived(49750, insert=False)))
    return study, control


def test_lineage_skips_a_lap_superseded_mid_pass():
    report = archived(49700, [point("a", "human-1", WR, 49790), point("b", "a", 49790, 49780),
                              point("c", "a", 49790, 49700)], final="c")
    assert [p["lap_id"] for p in score_b.lineage(report)] == ["c", "a"]


def test_stones_count_only_switches_from_slower_elites_and_split_by_source():
    report = archived(49710, [point("a", "human-1", WR, 49790, "switch", 50000, "human"),
                              point("b", "a", 49790, 49780, "switch", 49800, "search"),
                              point("c", "b", 49780, 49770, "switch", 49775, "human"),
                              point("d", "c", 49770, 49710)], final="d", labels=(1, 0))
    result = score_b.stones(report)
    assert (result["human_ms"], result["search_ms"], result["slower_stone_gain_ms"]) == (25, 10, 35)
    assert result["faster_elite_gain_ms"] == 10
    assert result["ordinary_gain_ms"] == 60
    assert result["off_wr_share"] == 0.5


def stone_lap(gain):
    return (point("s", "human-1", WR, WR - gain, "switch", 50000),), "s"


M1 = [49740, 49740, 49740, 49740, 49740]


def test_primary_passes_on_four_seeds_and_stones_need_three_seeds(tmp_path):
    runs = {0: stone_lap(95), 1: stone_lap(95), 2: stone_lap(95), 3: stone_lap(5)}
    result = score_b.score(*write(tmp_path, M1, [49720, 49720, 49720, 49720, 49750], runs))
    assert result["primary_b_vs_m1"]["pass"]
    assert result["stepping_stones"] == {**result["stepping_stones"], "contribute": True, "seeds_reaching": 3}


def test_stones_threshold_is_inclusive_and_two_seeds_do_not_contribute(tmp_path):
    runs = {0: stone_lap(10), 1: stone_lap(10), 2: stone_lap(9)}
    result = score_b.score(*write(tmp_path, M1, [49720] * 5, runs))
    assert result["stepping_stones"]["seeds_reaching"] == 2
    assert not result["stepping_stones"]["contribute"]


def test_failed_primary_means_stones_do_not_contribute(tmp_path):
    runs = {i: stone_lap(95) for i in range(5)}
    result = score_b.score(*write(tmp_path, M1, [49720, 49720, 49720, 49750, 49750], runs))
    assert not result["primary_b_vs_m1"]["pass"]
    assert result["stepping_stones"]["seeds_reaching"] == 5
    assert not result["stepping_stones"]["contribute"]


def test_unverified_lap_or_swapped_arm_is_refused(tmp_path):
    study, control = write(tmp_path, M1, [49720] * 5)
    path = study / "m1-b-human-seed8.json"
    report = json.loads(path.read_text())
    report["archive"]["insert"] = True
    path.write_text(json.dumps(report))
    with pytest.raises(ValueError, match="insertion"):
        score_b.score(study, control)
    report["final_verification"]["ok"] = False
    path.write_text(json.dumps(report))
    with pytest.raises(ValueError, match="verification"):
        score_b.score(study, control)


def test_archive_stats_are_reported(tmp_path):
    result = score_b.score(*write(tmp_path, M1, [49720] * 5))
    row = result["archive"]["m1-b"][0]
    assert (row["switch_finish_rate"], row["switch_tick_share"]) == (0.5, 0.2)
    assert (row["cells_occupied"], row["search_elites"]) == (2, 1)
