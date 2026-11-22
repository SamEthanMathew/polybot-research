"""S2 scorer (tools/score_s2.py) on deterministic fixtures."""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_s2", ROOT / "tools" / "score_s2.py")
s2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s2)


def write_run(path, track, seed, gain, safeset, ok=True, params=None):
    _, frames, _ = s2.TRACKS[track]
    path.parent.mkdir(parents=True, exist_ok=True)
    if params is None:
        params = {"value": "safeset", "safeset": dict(s2.SAFESET)} if safeset else {"proposals": "pulse"}
    path.write_text(json.dumps({"base_frames": frames, "seed": seed, "final_frames": frames - gain,
                                "budget_ticks": s2.score_s1.score_multitrack.budget(frames),
                                "final_verification": {"ok": ok}, "params": params,
                                "stats": {"passes": 10, "finished": 4 if safeset else 8}}))


def setup(tmp, ss_gain, ctl_gain):
    bench, ctl = tmp / "s2", tmp / "s1"
    for i, track in enumerate(s2.TRACKS):
        for seed in s2.SEEDS:
            write_run(bench / track / f"g1-pulse-ss-seed{seed}.json", track, seed, ss_gain(i, seed), True)
            write_run(ctl / track / f"g1-pulse-seed{seed}.json", track, seed, ctl_gain(i, seed), False)
    return bench, ctl


def test_pass_when_safeset_beats_control(tmp_path):
    bench, ctl = setup(tmp_path, lambda i, s: 30 + s, lambda i, s: 10)
    out = s2.score(bench, ctl)
    assert out["primary_ss_vs_g1_pulse"]["faster"] == 25 and out["pass"] is True
    assert out["finished_share"]["g1-pulse-ss"]["summer-5"]["median"] == pytest.approx(0.4)
    assert out["gap_recovered"]["g1-pulse-ss"]["summer-5"]["per_seed"][0] == pytest.approx(32 / 186)


def test_fail_on_ties_and_losses(tmp_path):
    # Faster on 2 tracks (10 pairs), tied on 2, slower on 1: fails the 15-pair rule.
    bench, ctl = setup(tmp_path, lambda i, s: [20, 20, 5, 5, 0][i], lambda i, s: 5)
    out = s2.score(bench, ctl)
    assert out["primary_ss_vs_g1_pulse"]["faster"] == 10 and out["pass"] is False


def test_rejects_unfrozen_or_wrong_arm(tmp_path):
    bench, ctl = setup(tmp_path, lambda i, s: 1, lambda i, s: 0)
    write_run(bench / "winter-5" / "g1-pulse-ss-seed3.json", "winter-5", 3, 1, True,
              params={"value": "safeset", "safeset": {"radius": 4, "headingTolDeg": 20}})
    with pytest.raises(ValueError, match="frozen"):
        s2.score(bench, ctl)
    write_run(bench / "winter-5" / "g1-pulse-ss-seed3.json", "winter-5", 3, 1, True)
    write_run(ctl / "desert-1" / "g1-pulse-seed4.json", "desert-1", 4, 0, False, params={"value": "safeset"})
    with pytest.raises(ValueError, match="control"):
        s2.score(bench, ctl)


def test_rejects_unverified(tmp_path):
    bench, ctl = setup(tmp_path, lambda i, s: 1, lambda i, s: 0)
    write_run(bench / "summer-7" / "g1-pulse-ss-seed2.json", "summer-7", 2, 1, True, ok=False)
    with pytest.raises(ValueError, match="verification"):
        s2.score(bench, ctl)
