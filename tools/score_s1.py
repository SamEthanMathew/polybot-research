"""Score S1 (pulse-proposal forward search on the known-gap benchmark) as declared in docs/research/log.md
("S1 declaration", 2026-11-16).

Benchmark: five tracks, each started from a slower PolyTAS lap whose gap to that track's fastest PolyTAS lap is known
(PolyTAS: github.com/nickita-khylkouski/polytrack-tas, MIT). Seeds 2-6. Budget per track B = 3e9 x base frames /
49,815 rounded to 1e7 ticks (score_multitrack.budget), equal for every arm.

Arms: g1-pulse = search_g1.mjs --beam 1 --proposals pulse; m1 = search_m1.mjs --candidates 128 (the A2 M1 runs on four
tracks, new runs on summer-5); g1-random = search_g1.mjs --beam 1 --proposals random (ablation, run only if the
primary passes).

Primary: over the 25 (track, seed) pairs, g1-pulse is faster than m1 in >= 15 pairs AND median paired difference > 0
AND exact Wilcoxon p < 0.05. Ablation (only if run): same rule for g1-pulse vs g1-random. Reported, not gated:
per-track paired comparisons, and the fraction of the known gap recovered, (base - lap) / (base - PolyTAS best).

Usage: .venv/bin/python tools/score_s1.py [--dir runs/research/s1/bench] [--m1-dir runs/research/multitrack]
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


score_p4b = _load("score_p4b")
score_multitrack = _load("score_multitrack")

# track: (base position, base frames, fastest PolyTAS frames)
TRACKS = {"summer-5": (2, 49_763, 49_577), "winter-3": (2, 34_378, 34_219), "winter-5": (3, 18_306, 18_148),
          "desert-1": (2, 25_139, 25_009), "summer-7": (3, 31_129, 31_029)}
SEEDS = (2, 3, 4, 5, 6)
MIN_FASTER = 15
ALPHA = 0.05


def load_lap(path: Path, track: str, seed: int) -> int:
    run = json.loads(path.read_text())
    _, frames, _ = TRACKS[track]
    if run["final_verification"]["ok"] is not True:
        raise ValueError(f"{path} failed verification")
    if run["base_frames"] != frames or run["budget_ticks"] != score_multitrack.budget(frames) or run["seed"] != seed:
        raise ValueError(f"{path}: base, budget or seed differs from the declaration")
    return int(run["final_frames"])


def arm_laps(directory: Path, arm: str) -> dict:
    out = {}
    for track in TRACKS:
        files = {s: directory / track / f"{arm}-seed{s}.json" for s in SEEDS}
        if not all(f.exists() for f in files.values()):
            return {}
        out[track] = [load_lap(files[s], track, s) for s in SEEDS]
    return out


def rule(cmp: dict) -> bool:
    return bool(cmp["faster"] >= MIN_FASTER and cmp["median_diff_ms"] > 0 and cmp["wilcoxon_p"] < ALPHA)


def pooled(arm: dict, ref: dict) -> dict:
    out = {k: v for k, v in score_p4b.compare(sum(arm.values(), []), sum(ref.values(), [])).items() if k != "pass"}
    out["pass"] = rule(out)
    return out


def gap_recovered(laps: dict) -> dict:
    out = {}
    for track, ms in laps.items():
        _, base, best = TRACKS[track]
        frac = [(base - m) / (base - best) for m in ms]
        out[track] = {"median": float(np.median(frac)), "per_seed": frac}
    return out


def score(bench: Path, m1_dir: Path) -> dict:
    g = arm_laps(bench, "g1-pulse")
    # M1 controls: new runs on summer-5 (bench), the A2 runs on the other four tracks (same base, budget and seeds).
    m1 = {t: [load_lap((bench if t == "summer-5" else m1_dir) / t / f"m1-seed{s}.json", t, s) for s in SEEDS]
          for t in TRACKS}
    primary = pooled(g, m1)
    out = {"laps_ms": {"g1-pulse": g, "m1": m1},
           "primary_g1_pulse_vs_m1": {**primary, "role": "primary"},
           "per_track_vs_m1": {t: {k: v for k, v in score_p4b.compare(g[t], m1[t]).items() if k != "pass"}
                               for t in TRACKS},
           "gap_recovered": {"g1-pulse": gap_recovered(g), "m1": gap_recovered(m1)}}
    rnd = arm_laps(bench, "g1-random")
    if rnd:
        out["laps_ms"]["g1-random"] = rnd
        out["ablation_pulse_vs_random"] = {**pooled(g, rnd), "role": "ablation"}
        out["gap_recovered"]["g1-random"] = gap_recovered(rnd)
    out["pass"] = primary["pass"]
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dir", type=Path, default=Path("runs/research/s1/bench"))
    parser.add_argument("--m1-dir", type=Path, default=Path("runs/research/multitrack"))
    args = parser.parse_args()
    print(json.dumps(score(args.dir, args.m1_dir), indent=1))


if __name__ == "__main__":
    main()
