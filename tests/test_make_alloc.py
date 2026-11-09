"""Item 13 allocation file (tools/make_alloc.py) on a synthetic profile."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("make_alloc", ROOT / "tools" / "make_alloc.py")
ma = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ma)


def profile():
    cols = ["kind", "mode", "changed", "end", "finished", "delta_ms"]
    pts = []
    for t in range(0, 4000, 100):
        win = t >= 3000  # second 3 has aligned edits that finish faster
        pts.append({"t": t, "rows": [["edit", "aligned", 1, t + 1, 1, -4 if win else 3] for _ in range(16)]})
    return {"columns": cols, "points": pts, "base_frames": 5500, "ticks": 123456, "seed": 7}


def test_counts_keep_the_mean_and_bounds_and_charge_the_profile():
    doc = ma.make_alloc(profile(), 128)
    assert len(doc["counts"]) == 6 and sum(doc["counts"]) == 6 * 128
    assert all(32 <= k <= 256 for k in doc["counts"])
    assert doc["counts"][3] == 256 and doc["counts"][0] == doc["counts"][1] == doc["counts"][2]
    assert doc["counts"][4] == doc["counts"][5] > doc["counts"][0]  # no profile points: w = 0.5, as in the gate
    assert doc["profile_ticks"] == 123456 and doc["segment_ms"] == 1000
