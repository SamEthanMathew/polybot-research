"""SFT prior rules S1-S3 on deterministic fixtures."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("phase4_sft", ROOT / "tools" / "phase4_sft.py")
sft = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sft)


def rows(arm, state, hit, gain, **extra):
    return [{"arm": arm, "state": state, "seed": s, "hit_rate": hit + s * 0.001, "median_gain_ms": gain + s * 0.01,
             **extra} for s in range(5)]


def distill(hit=0.5, gain=20):
    return [{"size": sft.SIZE, **r} for st in (True, False) for r in rows("distill", st, hit, gain)]


def test_all_rules_pass():
    data = rows("sft", True, 0.3, 10) + rows("sft", False, 0.2, 5)
    data += rows("both", True, 0.6, 25) + rows("both", False, 0.4, 10)
    verdict = sft.rules(data, distill())
    assert (verdict["S1"]["pass"], verdict["S2"]["pass"], verdict["S3"]["pass"]) == (True, True, True)
    assert verdict["S3"]["state"]["pass"] and not verdict["S3"]["state_free"]["pass"]


def test_s1_needs_the_hit_bar_and_positive_gain_on_every_seed():
    data = rows("sft", True, 0.18, 10) + rows("sft", False, 0.1, 5)
    data += rows("both", True, 0.1, 1) + rows("both", False, 0.1, 1)
    assert sft.rules(data, distill())["S1"]["pass"] is False
    data[0]["hit_rate"], data[0]["median_gain_ms"] = 0.5, -1
    data[1]["hit_rate"] = 0.5
    assert sft.rules(data, distill())["S1"]["pass"] is False


def test_paired_comparison_needs_every_seed_on_both_metrics():
    arm = {s: {"hit_rate": 0.6, "median_gain_ms": 2.0} for s in range(5)}
    ref = {s: {"hit_rate": 0.5, "median_gain_ms": 1.0} for s in range(5)}
    assert sft.beats(arm, ref)["pass"] is True
    ref[3] = {"hit_rate": 0.5, "median_gain_ms": 2.5}
    assert sft.beats(arm, ref)["pass"] is False
