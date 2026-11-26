"""Score the mechanism round as declared in docs/research/log.md ("Mechanism round declaration", 2026-11-26).

Benchmark: the S1 known-gap benchmark (score_s1.TRACKS; PolyTAS base laps, github.com/nickita-khylkouski/polytrack-tas,
MIT), same budgets (score_multitrack.budget), fresh seeds 7-11. Every arm is search_g1.mjs --beam 1 --candidates 128:

  g1-pulse       --proposals pulse                    (S1 tested arm, rerun on fresh seeds)
  g1-colored     --proposals colored                  (iCEM-style Brownian noise, frames-changed matched)
  g1-keymix      --proposals keymix                   (random edits, pulse's key mix, no held-throttle removal)
  g1-solid       --proposals solid                    (pulse with period = window)
  g1-pulse-ss    --proposals pulse --value safeset    (S2 tested arm, frozen knobs)
  g1-pulse-tube  --proposals pulse --value tube       (safe-set score against the current reference lap only)

Family F1 (does pulse structure matter?), Holm over 3: g1-pulse vs each of colored, keymix, solid.
Family F2 (S2 replication and mechanism), Holm over 2: g1-pulse-ss vs g1-pulse; g1-pulse-ss vs g1-pulse-tube.
Rule per comparison: tested arm faster in >= 15/25 (track, seed) pairs AND median paired difference > 0 AND
Holm-adjusted exact Wilcoxon p < 0.05 (ties count as not faster). Reported, not gated: g1-pulse-tube vs g1-pulse,
per-track comparisons, exact sign-flip over the five track means, leave-one-track-out p, gap recovered, and the
fixed-seed replicate SD (g1-pulse seeds 2-6 rerun on summer-5 and winter-3 against the S1 bench runs).

Usage: .venv/bin/python tools/score_mech.py [--dir runs/research/mech] [--s1-bench runs/research/s1/bench]
"""

from __future__ import annotations

import argparse
import importlib.util
import itertools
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
score_s1 = _load("score_s1")
score_multitrack = _load("score_multitrack")

TRACKS = score_s1.TRACKS
SEEDS = (7, 8, 9, 10, 11)
REPLICATE_TRACKS = ("summer-5", "winter-3")
REPLICATE_SEEDS = (2, 3, 4, 5, 6)
# arm: (proposals, value)
ARMS = {"g1-pulse": ("pulse", "none"), "g1-colored": ("colored", "none"), "g1-keymix": ("keymix", "none"),
        "g1-solid": ("solid", "none"), "g1-pulse-ss": ("pulse", "safeset"), "g1-pulse-tube": ("pulse", "tube")}
FAMILIES = {"F1": [("g1-pulse", "g1-colored"), ("g1-pulse", "g1-keymix"), ("g1-pulse", "g1-solid")],
            "F2": [("g1-pulse-ss", "g1-pulse"), ("g1-pulse-ss", "g1-pulse-tube")]}
REPORTED = [("g1-pulse-tube", "g1-pulse")]
MIN_FASTER = 15
ALPHA = 0.05


def load_lap(path: Path, track: str, seed: int, arm: str) -> int:
    run = json.loads(path.read_text())
    _, frames, _ = TRACKS[track]
    proposals, value = ARMS[arm]
    p = run["params"]
    problems = []
    if run["final_verification"]["ok"] is not True:
        problems.append("failed verification")
    if run["base_frames"] != frames or run["budget_ticks"] != score_multitrack.budget(frames) or run["seed"] != seed:
        problems.append("base, budget or seed differs from the declaration")
    if (p.get("proposals"), p.get("value", "none"), p.get("beam"), p.get("candidates")) != (proposals, value, 1, 128):
        problems.append(f"arm parameters differ from {arm}")
    if run.get("provenance", {}).get("dirty") is not False:
        problems.append("provenance missing or dirty")
    if problems:
        raise ValueError(f"{path}: {'; '.join(problems)}")
    return int(run["final_frames"])


def arm_laps(directory: Path, arm: str, seeds=SEEDS, tracks=TRACKS) -> dict:
    return {t: [load_lap(directory / t / f"{arm}-seed{s}.json", t, s, arm) for s in seeds] for t in tracks}


def holm(ps: list[float]) -> list[float]:
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj = [0.0] * len(ps)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(ps) - rank) * ps[i]))
        adj[i] = running
    return adj


def track_sign_flip(arm: dict, ref: dict) -> float:
    """Exact two-sided sign-flip p over the per-track mean differences (track as the unit)."""
    means = np.array([np.mean(np.asarray(ref[t], float) - np.asarray(arm[t], float)) for t in arm])
    obs = abs(means.sum())
    flips = [abs((means * np.array(s)).sum()) for s in itertools.product((1, -1), repeat=len(means))]
    return float(np.mean([f >= obs - 1e-9 for f in flips]))


def comparison(arm: dict, ref: dict) -> dict:
    out = {k: v for k, v in score_p4b.compare(sum(arm.values(), []), sum(ref.values(), [])).items() if k != "pass"}
    out["per_track"] = {t: {k: v for k, v in score_p4b.compare(arm[t], ref[t]).items() if k != "pass"} for t in arm}
    out["track_sign_flip_p"] = track_sign_flip(arm, ref)
    def without(laps: dict, t: str) -> list:
        return sum((laps[u] for u in laps if u != t), [])

    out["leave_one_track_out_p"] = {t: score_p4b.compare(without(arm, t), without(ref, t))["wilcoxon_p"] for t in arm}
    return out


def replicate_sd(directory: Path, s1_bench: Path) -> dict:
    out = {}
    for t in REPLICATE_TRACKS:
        rep = directory / "replicate" / t
        new = [load_lap(rep / f"g1-pulse-seed{s}.json", t, s, "g1-pulse") for s in REPLICATE_SEEDS]
        old = [score_s1.load_lap(s1_bench / t / f"g1-pulse-seed{s}.json", t, s) for s in REPLICATE_SEEDS]
        d = np.asarray(new, float) - np.asarray(old, float)
        out[t] = {"rerun_ms": new, "original_ms": old, "identical": int((d == 0).sum()),
                  "replicate_sd_ms": float(np.std(d, ddof=1) / np.sqrt(2)) if len(d) > 1 else None}
    return out


def score(directory: Path, s1_bench: Path) -> dict:
    bench = directory / "bench"
    laps = {arm: arm_laps(bench, arm) for arm in ARMS}
    families = {}
    for fam, pairs in FAMILIES.items():
        comps = {f"{a}_vs_{b}": comparison(laps[a], laps[b]) for a, b in pairs}
        for c, adj in zip(comps.values(), holm([c["wilcoxon_p"] for c in comps.values()]), strict=True):
            c["holm_p"] = adj
            c["pass"] = bool(c["faster"] >= MIN_FASTER and c["median_diff_ms"] > 0 and adj < ALPHA)
        families[fam] = comps
    reported = {f"{a}_vs_{b}": comparison(laps[a], laps[b]) for a, b in REPORTED}
    return {"laps_ms": laps, "families": families, "reported": reported,
            "gap_recovered": {arm: score_s1.gap_recovered(v) for arm, v in laps.items()},
            "replicate": replicate_sd(directory, s1_bench)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dir", type=Path, default=Path("runs/research/mech"))
    parser.add_argument("--s1-bench", type=Path, default=Path("runs/research/s1/bench"))
    args = parser.parse_args()
    print(json.dumps(score(args.dir, args.s1_bench), indent=1))


if __name__ == "__main__":
    main()
