"""Score requirements item 8 (A0 vs M1 at n = 10 seeds) as declared in docs/research/log.md.

Declaration: the log entry "Seeds-to-10 declaration".

Primary, paired over seeds 2-6 (phase3 study: M1 c = 128 and A0) and seeds 8-12 (M1 from the P4b `m1` arm, A0 new) at
B = 3e9 ticks. PASS if M1's final verified lap is faster in >= 8 of 10 pairs AND the median paired difference is > 0 AND
the exact two-sided Wilcoxon signed-rank p < 0.05. Secondary, declared: the new seeds 8-12 alone, in the earlier form
(>= 4 of 5 pairs AND median > 0). Reported, not gated: bootstrap 95% CI (10,000 resamples, seed 0), ticks to targets.

Usage: .venv/bin/python tools/score_seeds10.py [--dir runs/research/summer-5/seeds10]
           [--study runs/research/summer-5/phase3/study] [--p4b runs/research/summer-5/phase4/p4b]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location("score_p4b", Path(__file__).with_name("score_p4b.py"))
score_p4b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score_p4b)

OLD_SEEDS = (2, 3, 4, 5, 6)
NEW_SEEDS = (8, 9, 10, 11, 12)
SEEDS = OLD_SEEDS + NEW_SEEDS
TARGETS = (49_790, 49_765)
M1_KEYS = ("segment", "horizon", "metrePenaltyMs", "speedPenaltyMs", "headingPenaltyMs", "start", "candidates")


def load(path: Path) -> dict:
    report = json.loads(path.read_text())
    if report["final_verification"]["ok"] is not True:
        raise ValueError(f"{path} failed verification")
    return report


def check(seed: int, m1: dict, a0: dict, ref_m1: dict, ref_a0: dict) -> None:
    if any(m1["params"].get(k) != ref_m1["params"].get(k) for k in M1_KEYS):
        raise ValueError(f"seed {seed}: M1 parameters differ from the phase3 study")
    params = m1["params"]
    if params.get("ranker") or params.get("archive") or params.get("edit_params", "phase2") != "phase2":
        raise ValueError(f"seed {seed}: M1 is not plain M1")
    if a0["params"] != ref_a0["params"]:
        raise ValueError(f"seed {seed}: A0 parameters differ from the phase3 study")
    if a0["base_position"] != ref_a0["base_position"] or m1["base_frames"] != ref_m1["base_frames"]:
        raise ValueError(f"seed {seed}: different base lap")
    if m1["seed"] != seed or a0["seed"] != seed:
        raise ValueError(f"seed {seed}: seed mismatch")


def rule(result: dict, need: int, alpha: float | None) -> bool:
    ok = result["faster"] >= need and result["median_diff_ms"] > 0
    return bool(ok and (alpha is None or result["wilcoxon_p"] < alpha))


def score(directory: Path, study: Path, p4b: Path) -> dict:
    m1 = [load(study / f"m1-c128-seed{s}.json") for s in OLD_SEEDS]
    m1 += [load(p4b / f"m1-seed{s}.json") for s in NEW_SEEDS]
    a0 = [load(study / f"a0-seed{s}.json") for s in OLD_SEEDS]
    a0 += [load(directory / f"a0-seed{s}.json") for s in NEW_SEEDS]
    for seed, m, a in zip(SEEDS, m1, a0, strict=True):
        check(seed, m, a, m1[0], a0[0])
    laps = {name: [r["final_verification"]["replay_frames"] for r in runs] for name, runs in (("m1", m1), ("a0", a0))}
    primary = {k: v for k, v in score_p4b.compare(laps["m1"], laps["a0"]).items() if k != "pass"}
    primary["pass"] = rule(primary, 8, 0.05)
    n = len(OLD_SEEDS)
    new = {k: v for k, v in score_p4b.compare(laps["m1"][n:], laps["a0"][n:]).items() if k != "pass"}
    new["pass"] = rule(new, 4, None)
    ticks = {arm: {str(t): score_p4b.median_ticks([score_p4b.ticks_to_reach(r["trajectory"], t) for r in runs])
                   for t in TARGETS} for arm, runs in (("m1", m1), ("a0", a0))}
    return {"seeds": SEEDS, "laps_ms": laps, "median_lap_ms": {k: float(np.median(v)) for k, v in laps.items()},
            "primary_m1_vs_a0_n10": {**primary, "role": "primary"},
            "secondary_new_seeds_8_12": {**new, "role": "secondary"},
            "median_ticks_to_target": ticks,
            "a0_new_ticks": {s: r["ticks"] for s, r in zip(NEW_SEEDS, a0[n:], strict=True)},
            "a0_new_wall_s": {s: r["wall_s"] for s, r in zip(NEW_SEEDS, a0[n:], strict=True)}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=Path("runs/research/summer-5/seeds10"))
    parser.add_argument("--study", type=Path, default=Path("runs/research/summer-5/phase3/study"))
    parser.add_argument("--p4b", type=Path, default=Path("runs/research/summer-5/phase4/p4b"))
    args = parser.parse_args(argv)
    text = json.dumps(score(args.dir, args.study, args.p4b), indent=2)
    (args.dir / "seeds10_score.json").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
