"""Item 14 budget-sweep scorer (tools/score_csweep.py) on deterministic fixtures."""

import importlib.util
import json
from pathlib import Path

import pytest

pytest.importorskip("scipy")
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_csweep", ROOT / "tools" / "score_csweep.py")
cs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cs)


def write(path, frames, c, ranker, top=None, budget=3_000_000_000):
    params = {"candidates": c, "ranker": "r.json" if ranker else None, "pool": 512 if ranker else None,
              "top": (c // 2 if top is None else top) if ranker else None}
    path.write_text(json.dumps({"final_verification": {"ok": True, "replay_frames": frames}, "params": params,
                                "budget_ticks": budget}))


def build(tmp, pi16_faster=True, top=None):
    d, p4b = tmp / "csweep", tmp / "p4b"
    d.mkdir()
    p4b.mkdir()
    for i, s in enumerate(cs.SEEDS):
        for c in cs.CS:
            write(d / f"m1-c{c}-seed{s}.json", 49_760 + i, c, False)
            faster = pi16_faster if c == 16 else False
            write(d / f"m1-pi-c{c}-seed{s}.json", 49_750 + i if faster else 49_770 + i, c, True, top)
        write(p4b / f"m1-seed{s}.json", 49_736, 128, False)
        write(p4b / f"m1-pi-seed{s}.json", 49_745, 128, True)
    return d, p4b


def test_primary_passes_when_the_prior_helps_at_c16(tmp_path):
    out = cs.score(*build(tmp_path))
    assert out["primary"]["pass"] is True and out["secondary"]["pass"] is False
    assert out["trend_median_diff_ms"] == {16: 10.0, 32: -10.0, 128: -9.0}


def test_primary_fails_otherwise(tmp_path):
    assert cs.score(*build(tmp_path, pi16_faster=False))["primary"]["pass"] is False


def test_wrong_mixture_is_refused(tmp_path):
    with pytest.raises(ValueError):
        cs.score(*build(tmp_path, top=64))
