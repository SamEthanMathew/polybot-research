"""A1 sensitivity scorer (tools/score_sensitivity.py) on deterministic synthetic profiles."""

import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_sensitivity", ROOT / "tools" / "score_sensitivity.py")
ss = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ss)

OFFSETS = [250, 500, 1000, 2000, 3000]
COLUMNS = ["kind", "mode", "changed", "end", "finished", "delta_ms", *[f"dist_{d}ms" for d in OFFSETS], "ops"]
FRAMES = 10_000


def row(kind, mode, t, finished=1, delta=0, dist=(0.1, 0.2, 0.4, 0.8, 1.6), changed=1):
    return [kind, mode, changed, t + 1, finished, delta if finished else None, *dist, ""]


def point(t, controlled):
    """Edits: open loop finishes within 20 ms iff `controlled`; aligned always finishes.
    Flips grow e-fold per second."""
    rows = []
    for _ in range(4):
        rows.append(row("edit", "open", t, finished=1 if controlled else 0, delta=-5))
        rows.append(row("edit", "aligned", t, delta=40))
    dist = tuple(0.1 * math.exp(d / 1000) for d in OFFSETS)
    for _ in range(4):
        rows.append(row("flip", "open", t, dist=dist))
        rows.append(row("flip", "aligned", t, dist=dist))
    return {"t": t, "rows": rows}


def profile(cut):
    times = range(0, FRAMES - 1050 + 1, 100)
    return {"base_frames": FRAMES, "params": {"offsetsMs": OFFSETS}, "columns": COLUMNS,
            "crossings": [1000 * k for k in range(1, 9)], "points": [point(t, t >= cut) for t in times]}


def a0(seed, windows):
    return {"seed": seed, "base_frames": FRAMES, "params": {"window_ms": [100, 1500]},
            "trajectory": [{"frames": FRAMES}] + [{"window": [w, w + 500]} for w in windows]}


def test_point_metrics_rates_slope_and_horizon():
    m = ss.point_metrics(point(500, True), COLUMNS, FRAMES, OFFSETS)
    assert m["F_open"] == 1 and m["L_open"] == 1 and m["P_improve_open"] == 1
    assert m["F_aligned"] == 1 and m["L_aligned"] == 0 and m["P_improve_aligned"] == 0
    assert m["lambda"] == pytest.approx(1.0)
    assert m["h_ms"] == 3000  # 0.1 e^3 = 2.0 m is the first median >= 1 m
    m = ss.point_metrics(point(500, False), COLUMNS, FRAMES, OFFSETS)
    assert m["F_open"] == 0 and m["L_open"] == 0


def test_aborted_flips_count_as_diverged_and_late_offsets_are_dropped():
    p = {"t": 100, "rows": [row("flip", "open", 100, finished=0, dist=(0.1, None, None, None, None)) for _ in range(3)]}
    m = ss.point_metrics(p, COLUMNS, FRAMES, OFFSETS)
    assert m["D"][0] == pytest.approx(0.1) and m["D"][1] == math.inf
    assert m["h_ms"] == 500 and math.isnan(m["lambda"])
    late = {"t": FRAMES - 600, "rows": [row("flip", "open", FRAMES - 600)]}
    m = ss.point_metrics(late, COLUMNS, FRAMES, OFFSETS)
    assert not math.isnan(m["D"][1]) and all(math.isnan(x) for x in m["D"][2:])


def test_unchanged_edits_are_excluded():
    p = {"t": 0, "rows": [row("edit", "open", 0, changed=0), row("edit", "open", 0, finished=0)]}
    m = ss.point_metrics(p, COLUMNS, FRAMES, OFFSETS)
    assert m["n_open"] == 1 and m["F_open"] == 0


def test_null_weights_follow_uniform_start_and_length():
    times = np.arange(0, FRAMES - 1050 + 1, 100)
    w = ss.null_weights(times, FRAMES)
    assert w.sum() == pytest.approx(1)
    assert np.all(np.diff(w) <= 1e-12)  # late starts are only possible for short windows
    assert w[0] == pytest.approx(w[10], rel=0.02)


def test_primary_passes_when_events_follow_controllability():
    prof = profile(cut=7000)
    reports = {s: a0(s, [7200 + 100 * k + s for k in range(10)]) for s in range(5)}
    out = ss.score(prof, reports)
    times = np.array([p["t"] for p in prof["points"]])
    w = ss.null_weights(times, FRAMES)
    expected = w[times < 7000].sum() + 0.5 * w[times >= 7000].sum()  # every event is controlled; ties count half
    assert out["P1"]["auc"] == pytest.approx(expected) and out["P1"]["pass"] is True
    assert out["S1"]["pass"] is True and out["S1"]["F_open_pre"] == 0
    assert [s["section"] for s in out["per_section"]] == list(range(1, 10))


def test_primary_fails_when_events_ignore_controllability():
    prof = profile(cut=7000)
    rng = np.random.default_rng(1)
    reports = {s: a0(s, list(rng.integers(0, 8000, 30))) for s in range(5)}
    out = ss.score(prof, reports)
    assert out["P1"]["pass"] is False
    assert 0.3 < out["P1"]["auc"] < 0.7


def test_mismatched_base_or_window_is_refused():
    prof = profile(cut=7000)
    bad = a0(1, [7500])
    bad["base_frames"] = FRAMES + 1
    with pytest.raises(ValueError):
        ss.score(prof, {1: bad})
    bad = a0(1, [7500])
    bad["params"]["window_ms"] = [100, 1000]
    with pytest.raises(ValueError):
        ss.score(prof, {1: bad})


def test_survival_ignores_no_effect_edits_and_locates_the_horizon():
    prof = profile(cut=7000)
    for pt in prof["points"]:  # controlled open-loop edits change the lap by -5 ms; add a no-effect edit everywhere
        pt["rows"].append(row("edit", "open", pt["t"], delta=0))
    m = ss.point_metrics(prof["points"][0], COLUMNS, FRAMES, OFFSETS)
    assert m["L_open"] == pytest.approx(0.2) and m["S_open"] == 0
    # Survival 0.8 from 7.0 s; the 2 s look-ahead window first averages >= 5% when it holds two such points (t = 5.2 s).
    assert ss.horizon_remaining_s(prof) == pytest.approx((FRAMES - 5200) / 1000)
    reports = {s: a0(s, [7200 + 100 * k + s for k in range(10)]) for s in range(5)}
    out = ss.score_survival(prof, reports)
    assert out["pass"] is True and out["auc"] > 0.85
