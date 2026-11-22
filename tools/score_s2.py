"""Score S2 (sampled safe-set terminal value for G1) as declared in docs/research/log.md ("S2 declaration",
2026-11-22).

Benchmark: the S1 known-gap benchmark unchanged (score_s1.TRACKS: five tracks, slower PolyTAS base laps, gap to the
fastest PolyTAS lap known; PolyTAS: github.com/nickita-khylkouski/polytrack-tas, MIT). Seeds 2-6, budget per track
score_multitrack.budget(base frames), equal for both arms.

Arms: g1-pulse-ss = search_g1.mjs --beam 1 --proposals pulse --value safeset (SAFESET_PARAMS frozen: r 2 m, heading
tol 30 deg), runs in runs/research/s2/bench; g1-pulse (control) = the S1 bench runs in runs/research/s1/bench, valid
because the default path (--value none) is proven unchanged by tests/test_search_g1.mjs.

Primary: over the 25 (track, seed) pairs, g1-pulse-ss is faster than g1-pulse in >= 15 pairs AND median paired
difference > 0 AND exact Wilcoxon p < 0.05 (ties count as not faster). Reported, not gated: per-track paired
comparisons, gap recovered per arm, and the finished share of passes per arm.

Usage: .venv/bin/python tools/score_s2.py [--dir runs/research/s2/bench] [--control-dir runs/research/s1/bench]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


score_s1 = _load("score_s1")
score_p4b = score_s1.score_p4b
TRACKS, SEEDS = score_s1.TRACKS, score_s1.SEEDS
SAFESET = {"radius": 2, "headingTolDeg": 30}
ARM, CONTROL = "g1-pulse-ss", "g1-pulse"


def check_arm(path: Path, safeset: bool) -> None:
    params = json.loads(path.read_text()).get("params", {})
    if safeset and (params.get("value") != "safeset" or params.get("safeset") != SAFESET):
        raise ValueError(f"{path}: not a frozen safe-set run ({params.get('value')}, {params.get('safeset')})")
    if not safeset and params.get("value", "none") != "none":
        raise ValueError(f"{path}: control run uses a value function")


def laps(directory: Path, arm: str, safeset: bool) -> dict:
    out = {}
    for track in TRACKS:
        files = [directory / track / f"{arm}-seed{s}.json" for s in SEEDS]
        for f in files:
            check_arm(f, safeset)
        out[track] = [score_s1.load_lap(f, track, s) for f, s in zip(files, SEEDS, strict=True)]
    return out


def finished_share(directory: Path, arm: str) -> dict:
    out = {}
    for track in TRACKS:
        shares = []
        for s in SEEDS:
            stats = json.loads((directory / track / f"{arm}-seed{s}.json").read_text()).get("stats", {})
            shares.append(stats["finished"] / stats["passes"] if stats.get("passes") else None)
        known = [x for x in shares if x is not None]
        out[track] = {"median": float(np.median(known)) if known else None, "per_seed": shares}
    return out


def score(bench: Path, control_dir: Path) -> dict:
    ss, ctl = laps(bench, ARM, True), laps(control_dir, CONTROL, False)
    primary = score_s1.pooled(ss, ctl)
    return {"laps_ms": {ARM: ss, CONTROL: ctl},
            "primary_ss_vs_g1_pulse": {**primary, "role": "primary"},
            "per_track": {t: {k: v for k, v in score_p4b.compare(ss[t], ctl[t]).items() if k != "pass"}
                          for t in TRACKS},
            "gap_recovered": {ARM: score_s1.gap_recovered(ss), CONTROL: score_s1.gap_recovered(ctl)},
            "finished_share": {ARM: finished_share(bench, ARM), CONTROL: finished_share(control_dir, CONTROL)},
            "pass": primary["pass"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dir", type=Path, default=Path("runs/research/s2/bench"))
    parser.add_argument("--control-dir", type=Path, default=Path("runs/research/s1/bench"))
    args = parser.parse_args()
    print(json.dumps(score(args.dir, args.control_dir), indent=1))


if __name__ == "__main__":
    main()
