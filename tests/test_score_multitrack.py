"""A2 multi-track scorer (tools/score_multitrack.py) on deterministic fixtures."""

import importlib.util
import json
from pathlib import Path

import pytest

pytest.importorskip("scipy")
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_multitrack", ROOT / "tools" / "score_multitrack.py")
mt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mt)

OFFSETS = [250, 500, 1000, 2000, 3000]
COLUMNS = ["kind", "mode", "changed", "end", "finished", "delta_ms", *[f"dist_{d}ms" for d in OFFSETS], "ops"]


def profile(frames, cut):
    def pt(t):
        ok = t >= cut
        rows = [["edit", "open", 1, t + 1, int(ok), 5 if ok else None, 1, 1, 1, 1, 1, ""] for _ in range(4)]
        rows += [["edit", "aligned", 1, t + 1, 1, 30, 1, 1, 1, 1, 1, ""] for _ in range(4)]
        return {"t": t, "rows": rows}
    return {"base_frames": frames, "params": {"offsetsMs": OFFSETS}, "columns": COLUMNS,
            "crossings": [frames * k // 9 for k in range(1, 9)],
            "points": [pt(t) for t in range(0, frames - 1050 + 1, 100)]}


def run(seed, frames, base, budget, windows=()):
    return {"seed": seed, "base_frames": base, "budget_ticks": budget, "params": {"window_ms": [100, 1500]},
            "final_verification": {"ok": True, "replay_frames": frames},
            "trajectory": [{"frames": base}] + [{"window": [w, w + 300]} for w in windows]}


def build(tmp, m1_wins_on):
    bases = {}
    for k, t in enumerate(mt.TRACKS):
        base = 20_000 + 1000 * k
        bases[t] = base
        b = mt.budget(base)
        d = tmp / t
        d.mkdir()
        (d / "a1-profile.json").write_text(json.dumps(profile(base, cut=base - 4000)))
        for s in mt.SEEDS:
            m1 = base - 50 if t in m1_wins_on else base - 10
            (d / f"m1-seed{s}.json").write_text(json.dumps(run(s, m1, base, b)))
            (d / f"a0-seed{s}.json").write_text(json.dumps(run(s, base - 20, base, b,
                                                               windows=[base - 3000 + 200 * i + s for i in range(8)])))
    return bases


def test_budget_scales_with_lap_length():
    assert mt.budget(49_815) == 3_000_000_000
    assert mt.budget(24_908) == 1_500_000_000


def test_primary_needs_three_of_four_tracks(tmp_path):
    bases = build(tmp_path, m1_wins_on=set(mt.TRACKS[:3]))
    out = mt.score(tmp_path, bases)
    assert out["primary"]["tracks_passing"] == 3 and out["primary"]["pass"] is True
    assert out["secondary"]["pass"] is True
    # Survival 1.0 from 4 s before the finish; one such point in the 2 s look-ahead window reaches 5%, so the horizon
    # is flagged 1.9 s earlier: 5.9 s remaining, inside the 4.7-14.0 s band.
    assert all(r["survival"]["horizon_remaining_s"] == pytest.approx(5.9) for r in out["tracks"].values())
    assert out["horizon_location"]["pass"] is True


def test_primary_fails_on_two_tracks(tmp_path):
    bases = build(tmp_path, m1_wins_on=set(mt.TRACKS[:2]))
    assert mt.score(tmp_path, bases)["primary"]["pass"] is False


def test_budget_or_base_mismatch_is_refused(tmp_path):
    bases = build(tmp_path, m1_wins_on=set(mt.TRACKS))
    p = tmp_path / mt.TRACKS[0] / "a0-seed2.json"
    r = json.loads(p.read_text())
    r["budget_ticks"] += 1
    p.write_text(json.dumps(r))
    with pytest.raises(ValueError):
        mt.score(tmp_path, bases)
