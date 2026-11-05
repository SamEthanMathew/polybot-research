"""Score the Phase 4 P4b study exactly as declared in docs/research/log.md ("P4b declaration").

Each comparison is per seed pair over seeds 8-12: PASS if the first arm's final verified lap is faster in >= 4 of 5
pairs AND the median paired difference is > 0. Also reported: bootstrap 95% CI of the median paired difference (10,000
resamples, seed 0), exact two-sided Wilcoxon p, and median ticks to first reach each target, censored at the budget.

Usage: .venv/bin/python tools/score_p4b.py [--dir runs/research/summer-5/phase4/p4b] [--out score.json]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon

ARMS = ("m1", "m1-pi", "m1-pi-statefree", "m1-small")
SEEDS = (8, 9, 10, 11, 12)
BUDGET = 3_000_000_000
TARGETS = (49_765, 49_740)
COMPARISONS = (  # (better-candidate, reference, role)
    ("m1-pi", "m1", "primary"),
    ("m1-pi-statefree", "m1", "secondary"),
    ("m1-small", "m1", "secondary"),
    ("m1-pi", "m1-pi-statefree", "secondary"),
    ("m1-pi", "m1-small", "secondary"),
)


def ticks_to_reach(trajectory: list[dict], target: int) -> int | None:
    """Ticks at the first trajectory point at or below ``target`` frames; None if censored."""
    for point in trajectory:
        if point["frames"] <= target:
            return point["ticks"]
    return None


def compare(arm_ms: list[int], ref_ms: list[int]) -> dict:
    """Paired comparison in ms; a positive difference means ``arm`` is faster."""
    diffs = np.asarray(ref_ms, dtype=float) - np.asarray(arm_ms, dtype=float)
    faster = int((diffs > 0).sum())
    median = float(np.median(diffs))
    rng = np.random.default_rng(0)
    medians = np.median(diffs[rng.integers(0, len(diffs), size=(10_000, len(diffs)))], axis=1)
    lo, hi = np.percentile(medians, [2.5, 97.5])
    nonzero = diffs[diffs != 0]
    p = float(wilcoxon(nonzero, mode="exact").pvalue) if len(nonzero) else 1.0
    return {"diffs_ms": diffs.tolist(), "faster": faster, "pairs": len(diffs), "median_diff_ms": median,
            "ci95_ms": [float(lo), float(hi)], "wilcoxon_p": p, "pass": bool(faster >= 4 and median > 0)}


def median_ticks(values: list[int | None], budget: int = BUDGET) -> dict:
    """Median with censored runs ranked last. ``value`` is None when the median itself is censored."""
    ordered = sorted(budget * 10 if v is None else v for v in values)
    median = float(np.median(ordered))
    return {"value": None if median > budget else median, "censored": sum(v is None for v in values)}


def score(directory: Path) -> dict:
    runs = {arm: {} for arm in ARMS}
    for arm in ARMS:
        for seed in SEEDS:
            report = json.loads((directory / f"{arm}-seed{seed}.json").read_text())
            if report["final_verification"]["ok"] is not True:
                raise ValueError(f"{arm} seed {seed} failed verification")
            runs[arm][seed] = report
    laps = {arm: [runs[arm][s]["final_verification"]["replay_frames"] for s in SEEDS] for arm in ARMS}
    efficiency = {}
    for target in TARGETS:
        efficiency[target] = {arm: median_ticks([ticks_to_reach(runs[arm][s]["trajectory"], target) for s in SEEDS])
                              for arm in ARMS}
        base = efficiency[target]["m1"]["value"]
        for arm in ARMS:
            value = efficiency[target][arm]["value"]
            efficiency[target][arm]["speedup_vs_m1"] = base / value if base and value else None
    proposer = {}
    for arm in ARMS:
        stats = [runs[arm][s]["stats"] for s in SEEDS]
        proposer[arm] = [x.get("proposer_ms", 0) / max(1, x.get("proposer_segments", 0)) for x in stats]
    return {"seeds": SEEDS, "laps_ms": laps, "median_lap_ms": {a: float(np.median(v)) for a, v in laps.items()},
            "comparisons": [{"arm": a, "ref": b, "role": role, **compare(laps[a], laps[b])}
                            for a, b, role in COMPARISONS],
            "ticks_to_target": efficiency, "proposer_ms_per_segment": proposer,
            "wall_s": {a: [runs[a][s]["wall_s"] for s in SEEDS] for a in ARMS}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=Path("runs/research/summer-5/phase4/p4b"))
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)
    result = score(args.dir)
    text = json.dumps(result, indent=2)
    (args.out or args.dir / "p4b_score.json").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
