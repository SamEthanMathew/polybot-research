"""Mechanism-round scorer (tools/score_mech.py) on deterministic fixtures."""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_mech", ROOT / "tools" / "score_mech.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def write_run(path, track, seed, gain, arm, **over):
    _, frames, _ = m.TRACKS[track]
    proposals, value = m.ARMS[arm]
    params = {"proposals": proposals, "beam": 1, "candidates": 128, **({"value": value} if value != "none" else {})}
    run = {"base_frames": frames, "seed": seed, "final_frames": frames - gain,
           "budget_ticks": m.score_multitrack.budget(frames), "final_verification": {"ok": True},
           "params": params, "provenance": {"dirty": False}}
    run.update(over)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(run))


def setup(tmp, gains):
    """gains: arm -> f(track_index, seed) -> ms."""
    for arm in m.ARMS:
        for i, t in enumerate(m.TRACKS):
            for s in m.SEEDS:
                write_run(tmp / "mech" / "bench" / t / f"{arm}-seed{s}.json", t, s, gains[arm](i, s), arm)
    for t in m.REPLICATE_TRACKS:
        for s in m.REPLICATE_SEEDS:
            write_run(tmp / "mech" / "replicate" / t / f"g1-pulse-seed{s}.json", t, s, 10 + (s % 2), "g1-pulse")
            write_run(tmp / "s1" / t / f"g1-pulse-seed{s}.json", t, s, 10, "g1-pulse")
    return tmp / "mech", tmp / "s1"


BASE = {arm: (lambda i, s: 10) for arm in m.ARMS}


def test_holm():
    assert m.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert m.holm([0.5]) == [0.5]


def test_pulse_beats_controls_and_ss_matches_tube(tmp_path):
    g = dict(BASE)
    g["g1-pulse"] = lambda i, s: 20 + s
    g["g1-pulse-ss"] = lambda i, s: 40 + s
    g["g1-pulse-tube"] = lambda i, s: 40 + s
    d, s1 = setup(tmp_path, g)
    out = m.score(d, s1)
    f1, f2 = out["families"]["F1"], out["families"]["F2"]
    assert all(c["pass"] for c in f1.values()) and all(c["faster"] == 25 for c in f1.values())
    assert f2["g1-pulse-ss_vs_g1-pulse"]["pass"] is True
    assert f2["g1-pulse-ss_vs_g1-pulse-tube"]["faster"] == 0 and f2["g1-pulse-ss_vs_g1-pulse-tube"]["pass"] is False
    assert f1["g1-pulse_vs_g1-colored"]["track_sign_flip_p"] == pytest.approx(2 / 32)
    rep = out["replicate"]["summer-5"]
    assert rep["identical"] == 3 and rep["replicate_sd_ms"] > 0


def test_holm_can_fail_a_raw_pass(tmp_path):
    g = dict(BASE)
    # pulse is faster than every control in 15 pairs by 1 ms and slower in 10 by 1 ms: raw p well above 0.05 anyway.
    g["g1-pulse"] = lambda i, s: 11 if (i * 5 + s) % 5 < 3 else 9
    d, s1 = setup(tmp_path, g)
    c = m.score(d, s1)["families"]["F1"]["g1-pulse_vs_g1-colored"]
    assert c["faster"] == 15 and c["holm_p"] >= c["wilcoxon_p"] and c["pass"] is False


def test_rejects_wrong_arm_parameters(tmp_path):
    d, s1 = setup(tmp_path, BASE)
    write_run(d / "bench" / "winter-5" / "g1-colored-seed8.json", "winter-5", 8, 10, "g1-pulse")
    with pytest.raises(ValueError, match="arm parameters"):
        m.score(d, s1)
    write_run(d / "bench" / "winter-5" / "g1-colored-seed8.json", "winter-5", 8, 10, "g1-colored",
              provenance={"dirty": True})
    with pytest.raises(ValueError, match="dirty"):
        m.score(d, s1)
