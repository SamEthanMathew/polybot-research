"""Score A2 (multi-track generalisation) as declared in docs/research/log.md ("A2 declaration", 2026-11-09).

Tracks: winter-3, winter-5, desert-1, summer-7: the four tracks other than Summer 5 with the largest gap between their
slowest and fastest PolyTAS run. Base lap: the slowest PolyTAS run of each track (most headroom). Seeds 2-6. Budget per
track B = 3e9 x base frames / 49,815, rounded to 1e7 ticks, equal for A0 and M1.

Primary: per track, M1's final verified lap is faster than A0's in >= 4 of 5 seed pairs AND the median paired
difference > 0; PASS if that holds on >= 3 of the 4 tracks. Secondary: on each track, the A1 primary statistic (AUC of
open-loop controllability at A0's accepted edits, tools/score_sensitivity.py, same bar) passes on >= 3 of the 4
tracks. Reported, not gated: per-track bootstrap CI and Wilcoxon p, and Spearman rho over the four tracks plus
Summer 5 between the pre-horizon fraction (share of grid points with L_open < 0.05) and M1's median advantage per
second of lap.

Usage: .venv/bin/python tools/score_multitrack.py [--dir runs/research/multitrack] [--summer5-profile ...]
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
score_sensitivity = _load("score_sensitivity")

TRACKS = ("winter-3", "winter-5", "desert-1", "summer-7")
SEEDS = (2, 3, 4, 5, 6)
TRACK_PASS = 3
PRE_L = 0.05
SUMMER5_LAP_MS = 49_815


def budget(base_frames: int) -> int:
    return int(round(3e9 * base_frames / SUMMER5_LAP_MS / 1e7) * 1e7)


def load_run(path: Path) -> dict:
    run = json.loads(path.read_text())
    if run["final_verification"]["ok"] is not True:
        raise ValueError(f"{path} failed verification")
    return run


def pre_horizon_fraction(profile: dict) -> float:
    cols, frames, offsets = profile["columns"], profile["base_frames"], profile["params"]["offsetsMs"]
    ls = [score_sensitivity.point_metrics(p, cols, frames, offsets)["L_open"] for p in profile["points"]]
    ls = [x for x in ls if not np.isnan(x)]
    return float(np.mean([x < PRE_L for x in ls]))


def score_track(track_dir: Path, base_frames: int) -> dict:
    b = budget(base_frames)
    m1 = {s: load_run(track_dir / f"m1-seed{s}.json") for s in SEEDS}
    a0 = {s: load_run(track_dir / f"a0-seed{s}.json") for s in SEEDS}
    for s in SEEDS:
        for name, run in (("m1", m1[s]), ("a0", a0[s])):
            if run["base_frames"] != base_frames or run["budget_ticks"] != b or run["seed"] != s:
                raise ValueError(f"{track_dir.name} {name} seed {s}: base, budget or seed differs from the declaration")
    cmp = score_p4b.compare([m1[s]["final_verification"]["replay_frames"] for s in SEEDS],
                            [a0[s]["final_verification"]["replay_frames"] for s in SEEDS])
    profile = json.loads((track_dir / "a1-profile.json").read_text())
    if profile["base_frames"] != base_frames:
        raise ValueError(f"{track_dir.name}: profile base differs")
    p1 = score_sensitivity.score(profile, a0)["P1"]
    return {"budget": b, "base_frames": base_frames, "m1_vs_a0": cmp, "P1": p1,
            "pre_horizon_fraction": pre_horizon_fraction(profile),
            "advantage_ms_per_s": cmp["median_diff_ms"] / (base_frames / 1000)}


def score(directory: Path, bases: dict[str, int], summer5: dict | None = None) -> dict:
    tracks = {t: score_track(directory / t, bases[t]) for t in TRACKS}
    primary = sum(r["m1_vs_a0"]["pass"] for r in tracks.values())
    secondary = sum(r["P1"]["pass"] for r in tracks.values())
    out = {"tracks": tracks, "primary": {"tracks_passing": primary, "pass": primary >= TRACK_PASS},
           "secondary": {"tracks_passing": secondary, "pass": secondary >= TRACK_PASS}}
    if summer5 is not None:
        from scipy.stats import spearmanr

        xs = [r["pre_horizon_fraction"] for r in tracks.values()] + [summer5["pre_horizon_fraction"]]
        ys = [r["advantage_ms_per_s"] for r in tracks.values()] + [summer5["advantage_ms_per_s"]]
        out["reported"] = {"spearman_pre_fraction_vs_advantage": float(spearmanr(xs, ys).statistic),
                           "points": list(zip(xs, ys, strict=True))}
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dir", type=Path, default=Path("runs/research/multitrack"))
    parser.add_argument("--tas", type=Path, default=Path("runs/tas"))
    parser.add_argument("--summer5-profile", type=Path, default=Path("runs/research/summer-5/a1/wr.json"))
    parser.add_argument("--summer5-advantage-ms", type=float, default=None,
                        help="M1's median advantage over A0 on Summer 5 seeds 2-6 (ms)")
    args = parser.parse_args()
    bases = {t: json.loads((args.tas / f"{t}.json").read_text())["entries"][-1]["frames"] for t in TRACKS}
    s5 = None
    if args.summer5_advantage_ms is not None:
        prof = json.loads(args.summer5_profile.read_text())
        s5 = {"pre_horizon_fraction": pre_horizon_fraction(prof),
              "advantage_ms_per_s": args.summer5_advantage_ms / (prof["base_frames"] / 1000)}
    print(json.dumps(score(args.dir, bases, s5), indent=1))


if __name__ == "__main__":
    main()
