"""S1 scorer (tools/score_s1.py) on deterministic fixtures."""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_s1", ROOT / "tools" / "score_s1.py")
s1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s1)


def write_run(path, track, seed, gain, ok=True, budget=None):
    _, frames, _ = s1.TRACKS[track]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"base_frames": frames, "seed": seed, "final_frames": frames - gain,
                                "budget_ticks": budget or s1.score_multitrack.budget(frames),
                                "final_verification": {"ok": ok}}))


def setup(tmp, g_gain, m1_gain, random_gain=None):
    bench, m1_dir = tmp / "bench", tmp / "mt"
    for i, track in enumerate(s1.TRACKS):
        for seed in s1.SEEDS:
            write_run(bench / track / f"g1-pulse-seed{seed}.json", track, seed, g_gain(i, seed))
            write_run((bench if track == "summer-5" else m1_dir) / track / f"m1-seed{seed}.json", track, seed,
                      m1_gain(i, seed))
            if random_gain:
                write_run(bench / track / f"g1-random-seed{seed}.json", track, seed, random_gain(i, seed))
    return bench, m1_dir


def test_pass_when_pulse_beats_m1_in_most_pairs(tmp_path):
    bench, m1_dir = setup(tmp_path, lambda i, s: 20 + s, lambda i, s: 0 if i else 10)
    out = s1.score(bench, m1_dir)
    p = out["primary_g1_pulse_vs_m1"]
    assert p["faster"] == 25 and p["pass"] is True and out["pass"] is True
    assert "ablation_pulse_vs_random" not in out
    s5 = out["gap_recovered"]["g1-pulse"]["summer-5"]
    assert s5["per_seed"][0] == pytest.approx(22 / 186)


def test_ties_do_not_count_as_faster(tmp_path):
    # Faster only on summer-5 and winter-3 (10 pairs); ties elsewhere: fails the 15-pair rule.
    bench, m1_dir = setup(tmp_path, lambda i, s: 30 if i < 2 else 0, lambda i, s: 0)
    out = s1.score(bench, m1_dir)
    assert out["primary_g1_pulse_vs_m1"]["faster"] == 10 and out["pass"] is False


def test_ablation_scored_when_present(tmp_path):
    bench, m1_dir = setup(tmp_path, lambda i, s: 20 + s, lambda i, s: 0, lambda i, s: 20 + s)
    out = s1.score(bench, m1_dir)
    assert out["ablation_pulse_vs_random"]["faster"] == 0 and out["ablation_pulse_vs_random"]["pass"] is False


def test_rejects_wrong_budget_and_unverified(tmp_path):
    bench, m1_dir = setup(tmp_path, lambda i, s: 1, lambda i, s: 0)
    write_run(bench / "winter-5" / "g1-pulse-seed3.json", "winter-5", 3, 1, budget=123)
    with pytest.raises(ValueError, match="budget"):
        s1.score(bench, m1_dir)
    write_run(bench / "winter-5" / "g1-pulse-seed3.json", "winter-5", 3, 1, ok=False)
    with pytest.raises(ValueError, match="verification"):
        s1.score(bench, m1_dir)
