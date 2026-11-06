"""Score E2 (small-edit bruteforce baseline) exactly as declared in docs/research/log.md ("E2 declaration").

Primary, paired over seeds 2-6 at B = 3e9 ticks: M1 c = 128 against bruteforce with SMALL_EDIT_PARAMS. PASS if M1's
final verified lap is faster in >= 4 of 5 pairs AND the median paired difference is > 0.

Usage: .venv/bin/python tools/score_e2.py [--dir runs/research/summer-5/e2]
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
BUDGET = 3_000_000_000
TARGETS = (49_790, 49_765)


def load(path: Path) -> dict:
    report = json.loads(path.read_text())
    if report["final_verification"]["ok"] is not True:
        raise ValueError(f"{path} failed verification")
    return report


def score(directory: Path, study: Path) -> dict:
    m1 = [load(study / f"m1-c128-seed{s}.json") for s in SEEDS]
    a0 = [load(study / f"a0-seed{s}.json") for s in SEEDS]
    small = [load(directory / f"e2-small-seed{s}.json") for s in SEEDS]
    for seed, report in zip(SEEDS, small, strict=True):
        if report["params"]["shift_ms"] != 5 or report["params"]["flip_ms"] != [5, 20]:
            raise ValueError(f"seed {seed}: not the small-edit parameters")
        if report["base_position"] != a0[0]["base_position"]:
            raise ValueError(f"seed {seed}: different base lap from A0")
    laps = {name: [r["final_verification"]["replay_frames"] for r in runs]
            for name, runs in (("m1", m1), ("a0", a0), ("small", small))}
    primary = score_p4b.compare(laps["m1"], laps["small"])
    reported = {k: v for k, v in score_p4b.compare(laps["small"], laps["a0"]).items() if k != "pass"}
    ticks = {str(t): score_p4b.median_ticks([score_p4b.ticks_to_reach(r["trajectory"], t) for r in small])
             for t in TARGETS}
    return {"seeds": SEEDS, "laps_ms": laps, "median_lap_ms": {k: float(np.median(v)) for k, v in laps.items()},
            "primary_m1_vs_small": {**primary, "role": "primary"}, "reported_small_vs_a0": reported,
            "small_median_ticks_to_target": ticks, "ticks": {s: r["ticks"] for s, r in zip(SEEDS, small, strict=True)},
            "wall_s": {s: r["wall_s"] for s, r in zip(SEEDS, small, strict=True)}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=Path("runs/research/summer-5/e2"))
    parser.add_argument("--study", type=Path, default=Path("runs/research/summer-5/phase3/study"))
    args = parser.parse_args(argv)
    text = json.dumps(score(args.dir, args.study), indent=2)
    (args.dir / "e2_score.json").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
