"""Score E1 (end-of-lap polish) exactly as declared in docs/research/log.md ("E1 declaration").

Primary, per seed over seeds 2-6, at equal ticks: bruteforce polish gain over 0.3e9 ticks against M1's own gain over
its last 0.3e9 ticks. PASS if polish gains more on >= 4 of 5 seeds AND the median paired difference is > 0.

Usage: .venv/bin/python tools/score_e1.py [--dir runs/research/summer-5/e1]
           [--study runs/research/summer-5/phase3/study]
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

SEEDS = (2, 3, 4, 5, 6)
M1_BUDGET = 3_000_000_000
POLISH_BUDGET = 300_000_000


def frames_at(trajectory: list[dict], ticks: int) -> int:
    """Best lap reached by ``ticks`` (the trajectory is ordered, and starts at tick 0)."""
    return min(point["frames"] for point in trajectory if point["ticks"] <= ticks)


def load(path: Path) -> dict:
    report = json.loads(path.read_text())
    if report["final_verification"]["ok"] is not True:
        raise ValueError(f"{path} failed verification")
    return report


def score(directory: Path, study: Path) -> dict:
    m1 = {s: load(study / f"m1-c128-seed{s}.json") for s in SEEDS}
    a0 = {s: load(study / f"a0-seed{s}.json") for s in SEEDS}
    polish = {s: load(directory / f"e1-polish-seed{s}.json") for s in SEEDS}
    for seed in SEEDS:
        if polish[seed]["base_frames"] != m1[seed]["final_verification"]["replay_frames"]:
            raise ValueError(f"seed {seed}: polish did not start from M1's final lap")
    m1_laps = [m1[s]["final_verification"]["replay_frames"] for s in SEEDS]
    polished = [polish[s]["final_verification"]["replay_frames"] for s in SEEDS]
    a0_laps = [a0[s]["final_verification"]["replay_frames"] for s in SEEDS]
    polish_gain = [b - p for b, p in zip(m1_laps, polished, strict=True)]
    m1_tail_gain = [frames_at(m1[s]["trajectory"], M1_BUDGET - POLISH_BUDGET) - lap
                    for s, lap in zip(SEEDS, m1_laps, strict=True)]
    primary = score_p4b.compare([-g for g in polish_gain], [-g for g in m1_tail_gain])
    return {"seeds": SEEDS, "m1_lap_ms": m1_laps, "polished_lap_ms": polished, "a0_lap_ms": a0_laps,
            "polish_gain_ms": polish_gain, "m1_last_0.3e9_gain_ms": m1_tail_gain,
            "median_polish_gain_ms": float(np.median(polish_gain)),
            "median_polished_lap_ms": float(np.median(polished)),
            "primary_polish_vs_m1_tail": {**primary, "role": "primary"},
            "reported_polished_3.3e9_vs_a0_3e9_unequal_budget": {
                k: v for k, v in score_p4b.compare(polished, a0_laps).items() if k != "pass"},
            "ticks": {s: polish[s]["ticks"] for s in SEEDS}, "wall_s": {s: polish[s]["wall_s"] for s in SEEDS}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=Path("runs/research/summer-5/e1"))
    parser.add_argument("--study", type=Path, default=Path("runs/research/summer-5/phase3/study"))
    args = parser.parse_args(argv)
    text = json.dumps(score(args.dir, args.study), indent=2)
    (args.dir / "e1_score.json").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
