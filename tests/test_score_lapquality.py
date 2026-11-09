"""Lap-quality horizon scorer (tools/score_lapquality.py) on deterministic fixtures."""

import importlib.util
import json
from pathlib import Path

import pytest

pytest.importorskip("scipy")
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_lapquality", ROOT / "tools" / "score_lapquality.py")
lq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lq)
lq.PERMUTATIONS = 2000

OFFSETS = [250, 500, 1000, 2000, 3000]
COLUMNS = ["kind", "mode", "changed", "end", "finished", "delta_ms", *[f"dist_{d}ms" for d in OFFSETS], "ops"]


def profile(frames, cut_remaining_ms, lam):
    """Survival 1 from `cut_remaining_ms` before the end; flip distances grow as exp(lam * s)."""
    dists = [round(0.01 * 2.718281828 ** (lam * d / 1000), 6) for d in OFFSETS]

    def pt(t):
        ok = t >= frames - cut_remaining_ms
        rows = [["edit", "open", 1, t + 1, int(ok), 5 if ok else None, *dists, ""] for _ in range(4)]
        rows += [["flip", "open", 1, t + 1, 1, 0, *dists, ""] for _ in range(4)]
        return {"t": t, "rows": rows}
    return {"base_frames": frames, "params": {"offsetsMs": OFFSETS}, "columns": COLUMNS,
            "points": [pt(t) for t in range(0, frames - 1050 + 1, 100)]}


def test_lap_selection_is_fixed():
    names = lq.lap_names()
    assert len(names) == 18 and names[0] == "lb-pos2" and names[-2] == "lb-pos50" and names[-1] == "tas-pos2"


def test_stats_recover_horizon_and_rate():
    s = lq.lap_stats(profile(20_000, 6000, 1.0))
    # Survival from 6.0 s remaining; the 2 s look-ahead flags it 1.9 s earlier.
    assert s["R"] == pytest.approx(7.9) and s["lam"] == pytest.approx(1.0, abs=1e-3)
    assert s["E"] == pytest.approx(7.9, abs=0.01)


def test_h1_and_h2_pass_when_horizon_tracks_lap_time_at_constant_budget(tmp_path):
    for k, name in enumerate(lq.lap_names()):
        frames = 20_000 + 50 * k
        cut = 4000 + 200 * k            # slower laps: horizon earlier
        lam = 8.0 / ((cut + 1900) / 1000)  # E = lam * R constant
        (tmp_path / f"{name}.json").write_text(json.dumps(profile(frames, cut, lam)))
    out = lq.score(tmp_path)["declared"]
    assert out["H1"] is True and out["rho_frames_R"] == pytest.approx(1.0)
    assert out["H2"] is True and out["cv_E"] < 0.01


def test_h1_fails_without_relation(tmp_path):
    for k, name in enumerate(lq.lap_names()):
        (tmp_path / f"{name}.json").write_text(json.dumps(profile(20_000 + 50 * k, 5000, 1.0)))
    out = lq.score(tmp_path)["declared"]
    assert out["H1"] is False and out["H2"] is False


def test_no_horizon_counts_as_zero():
    p = profile(20_000, 0, 1.0)
    assert lq.lap_stats(p)["R"] == 0.0
