"""Score the Component B extension (seeds 2-6 added, pooled n = 10) as declared in docs/research/log.md.

Declaration: the log entry "Component B extension declaration". The seeds 8-12 rule and its result
(tools/score_component_b.py) are unchanged; this is a separate, declared extension.

Primary, paired over seeds 2-6 (new m1-b runs; control M1 c = 128 from phase3/study) and seeds 8-12 (m1-b from the
Component B study; control P4b's m1) at B = 3e9 ticks: m1-b against m1. PASS if m1-b's final verified lap is faster in
>= 8 of 10 pairs AND the median paired difference is > 0 AND the exact two-sided Wilcoxon signed-rank p < 0.05.
Secondary, declared: seeds 2-6 alone in the original form (>= 4 of 5 pairs AND median > 0); m1-b vs m1-b-human pooled,
reported. Stepping stones contribute only if the primary passes AND >= 6 of 10 m1-b seeds have a slower-stone lineage
gain >= 10 ms. Reported, not gated: bootstrap 95% CI (10,000 resamples, seed 0), ticks to 49.740 / 49.720 s (censored
at B), switch-pass stats, wall time.

Usage: .venv/bin/python tools/score_component_b_n10.py [--dir runs/research/summer-5/component-b/seeds2-6]
           [--study-b runs/research/summer-5/component-b/study] [--study-m1 runs/research/summer-5/phase3/study]
           [--p4b runs/research/summer-5/phase4/p4b]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np


def _module(name: str):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


score_p4b = _module("score_p4b")
score_b = _module("score_component_b")

NEW_SEEDS = (2, 3, 4, 5, 6)
OLD_SEEDS = (8, 9, 10, 11, 12)
SEEDS = NEW_SEEDS + OLD_SEEDS
TARGETS = (49_740, 49_720)
FAMILIES_SHA256 = "97cdcda7e613bb1fa158570ef33875d36dac520b1060561ca67905a5519e1a94"
STONE_MS = 10
STONE_SEEDS = 6


def rule(result: dict, need: int, alpha: float | None) -> bool:
    ok = result["faster"] >= need and result["median_diff_ms"] > 0
    return bool(ok and (alpha is None or result["wilcoxon_p"] < alpha))


def check(seed: int, full: dict, human: dict, families_sha256: str) -> None:
    if full["archive"]["insert"] is not True or human["archive"]["insert"] is not False:
        raise ValueError(f"seed {seed}: arm does not match its insertion setting")
    for report in (full, human):
        if report["archive"]["families_sha256"] != families_sha256:
            raise ValueError(f"seed {seed}: families file differs from the declared one")
        if report.get("seed", seed) != seed:
            raise ValueError(f"seed {seed}: seed mismatch")


def score(directory: Path, study_b: Path, study_m1: Path, p4b: Path, families_sha256: str = FAMILIES_SHA256) -> dict:
    load = score_b.load
    runs = {
        "m1": [load(study_m1 / f"m1-c128-seed{s}.json") for s in NEW_SEEDS] + [load(p4b / f"m1-seed{s}.json")
                                                                               for s in OLD_SEEDS],
        "m1-b": [load(directory / f"m1-b-seed{s}.json") for s in NEW_SEEDS]
        + [load(study_b / f"m1-b-seed{s}.json") for s in OLD_SEEDS],
        "m1-b-human": [load(directory / f"m1-b-human-seed{s}.json") for s in NEW_SEEDS]
        + [load(study_b / f"m1-b-human-seed{s}.json") for s in OLD_SEEDS],
    }
    for seed, full, human in zip(SEEDS, runs["m1-b"], runs["m1-b-human"], strict=True):
        check(seed, full, human, families_sha256)
    laps = {arm: [r["final_verification"]["replay_frames"] for r in reports] for arm, reports in runs.items()}

    def compared(arm: str, ref: str, part: slice = slice(None)) -> dict:
        return {k: v for k, v in score_p4b.compare(laps[arm][part], laps[ref][part]).items() if k != "pass"}

    primary = compared("m1-b", "m1")
    primary["pass"] = rule(primary, 8, 0.05)
    n = len(NEW_SEEDS)
    fresh = compared("m1-b", "m1", slice(0, n))
    fresh["pass"] = rule(fresh, 4, None)
    efficiency = {}
    for target in TARGETS:
        row = {arm: score_p4b.median_ticks([score_p4b.ticks_to_reach(r["trajectory"], target) for r in reports])
               for arm, reports in runs.items()}
        base = row["m1"]["value"]
        for arm in row:
            row[arm]["speedup_vs_m1"] = base / row[arm]["value"] if base and row[arm]["value"] else None
        efficiency[str(target)] = row
    per_seed = [score_b.stones(r) for r in runs["m1-b"]]
    reaching = sum(s["slower_stone_gain_ms"] >= STONE_MS for s in per_seed)
    return {"seeds": SEEDS, "laps_ms": laps, "median_lap_ms": {k: float(np.median(v)) for k, v in laps.items()},
            "primary_b_vs_m1_n10": {**primary, "role": "primary"},
            "secondary_fresh_seeds_2_6": {**fresh, "role": "secondary"},
            "secondary_b_vs_b_human_n10": {**compared("m1-b", "m1-b-human"), "role": "reported"},
            "stepping_stones": {"contribute": bool(primary["pass"] and reaching >= STONE_SEEDS),
                                "seeds_reaching": reaching, "need": STONE_SEEDS, "per_seed": per_seed,
                                "b_human_per_seed": [score_b.stones(r) for r in runs["m1-b-human"]]},
            "ticks_to_target": efficiency,
            "archive": {arm: [score_b.archive_stats(r) for r in runs[arm]] for arm in ("m1-b", "m1-b-human")},
            "wall_s": {arm: [r["wall_s"] for r in reports] for arm, reports in runs.items()}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=Path("runs/research/summer-5/component-b/seeds2-6"))
    parser.add_argument("--study-b", type=Path, default=Path("runs/research/summer-5/component-b/study"))
    parser.add_argument("--study-m1", type=Path, default=Path("runs/research/summer-5/phase3/study"))
    parser.add_argument("--p4b", type=Path, default=Path("runs/research/summer-5/phase4/p4b"))
    args = parser.parse_args(argv)
    text = json.dumps(score(args.dir, args.study_b, args.study_m1, args.p4b), indent=2)
    (args.dir / "component_b_n10_score.json").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
