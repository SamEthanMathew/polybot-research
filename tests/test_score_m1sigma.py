"""Item 13 `m1-σ` scorer (tools/score_m1sigma.py) on deterministic fixtures."""

import importlib.util
import json
from pathlib import Path

import pytest

pytest.importorskip("scipy")
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_m1sigma", ROOT / "tools" / "score_m1sigma.py")
sm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sm)


def write(path, frames, budget, sigma):
    path.parent.mkdir(parents=True, exist_ok=True)
    params = {"candidates": 128, "ranker": None, "edit_params": "phase2",
              "alloc": "a.json" if sigma else None, "alloc_profile_ticks": 9 if sigma else None}
    path.write_text(json.dumps({"final_verification": {"ok": True, "replay_frames": frames}, "params": params,
                                "budget_ticks": budget}))


def build(tmp, sigma_better_on):
    d, study, p4b, mt = tmp / "sig", tmp / "study", tmp / "p4b", tmp / "mt"
    for i, s in enumerate(sm.SEEDS):
        write(sm.control_path(s, study, p4b), 49_740, 3_000_000_000, False)
        write(d / f"m1-sigma-seed{s}.json", 49_730 - i if i < sigma_better_on else 49_745, 3_000_000_000, True)
    for s in sm.W3_SEEDS:
        write(mt / "winter-3" / f"m1-seed{s}.json", 34_300, 2_070_000_000, False)
        write(d / "winter-3" / f"m1-sigma-seed{s}.json", 34_290, 2_070_000_000, True)
    return d, study, p4b, mt


def test_primary_needs_eight_of_ten_and_significance(tmp_path):
    out = sm.score(*build(tmp_path, 10))
    assert out["primary"]["faster"] == 10 and out["primary"]["pass"] is True
    assert out["secondary_winter3"]["pass"] is True and out["profile_ticks"] == [9] * 10


def test_primary_fails_at_seven(tmp_path):
    assert sm.score(*build(tmp_path, 7))["primary"]["pass"] is False


def test_control_with_allocation_is_refused(tmp_path):
    d, study, p4b, mt = build(tmp_path, 10)
    write(sm.control_path(2, study, p4b), 49_740, 3_000_000_000, True)
    with pytest.raises(ValueError):
        sm.score(d, study, p4b, mt)
