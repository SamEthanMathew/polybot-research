"""Score S0 (closed-loop tracker confirmatory test) as declared in docs/research/log.md ("S0 declaration", 2026-11-16).

Profiles: tools/polysim/sensitivity.mjs --modes open,aligned,tracker with the tracker parameters frozen from development
(headingGain 0.3, deadband 0.5), on two laps no S0 development run used: the Summer 5 leaderboard record (position 1),
grid t in [2, 40) s, and the slower PolyTAS winter-3 lap (position 2), t in [2, 26) s. Both windows end
before each lap's measured horizon. Seed 1, grid 250 ms, 16 edits + 16 one-tick flips per point.

Per lap, over effective perturbations (changed == 1; edits and flips pooled), per mode: F = share that finish; S = share
that finish with delta != 0; I = number that finish faster than the base lap; median delta of effective finishers.

PASS (closed-loop tracking extends the horizon usefully) iff on BOTH laps:
  F_tracker >= 2 F_open  AND  median(delta | tracker, finished, delta != 0) <= 20 ms  AND  I_tracker > I_open.
Otherwise FAIL. Edits and flips are also reported separately.

Usage: .venv/bin/python tools/score_s0.py [--dir runs/research/s0/confirm]
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

LAPS = ("summer-5-wr", "winter-3-slow")
MODES = ("open", "aligned", "tracker")
F_RATIO = 2.0
MEDIAN_COST_MS = 20.0


def mode_stats(rows: list, col: dict, mode: str, kind: str | None = None) -> dict:
    eff = [r for r in rows if r[col["mode"]] == mode and r[col["changed"]] == 1
           and (kind is None or r[col["kind"]] == kind)]
    fin = [r for r in eff if r[col["finished"]] == 1]
    moved = [r[col["delta_ms"]] for r in fin if r[col["delta_ms"]] != 0]
    n = len(eff)
    return {"n": n, "F": len(fin) / n if n else math.nan, "S": len(moved) / n if n else math.nan,
            "I": sum(r[col["delta_ms"]] < 0 for r in fin),
            "median_delta_moved_ms": float(np.median(moved)) if moved else None}


def score_lap(profile: dict) -> dict:
    col = {c: i for i, c in enumerate(profile["columns"])}
    rows = [r for p in profile["points"] for r in p["rows"]]
    pooled = {m: mode_stats(rows, col, m) for m in MODES}
    t, o = pooled["tracker"], pooled["open"]
    cost = t["median_delta_moved_ms"]
    checks = {"F_ratio": bool(t["F"] >= F_RATIO * o["F"]),
              "median_cost": bool(cost is not None and cost <= MEDIAN_COST_MS),
              "more_improvements": bool(t["I"] > o["I"])}
    return {"pooled": pooled, "by_kind": {k: {m: mode_stats(rows, col, m, k) for m in MODES} for k in ("edit", "flip")},
            "checks": checks, "pass": all(checks.values())}


def score(directory: Path) -> dict:
    laps = {lap: score_lap(json.loads((directory / f"{lap}.json").read_text())) for lap in LAPS}
    return {"laps": laps, "pass": all(r["pass"] for r in laps.values())}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dir", type=Path, default=Path("runs/research/s0/confirm"))
    args = parser.parse_args()
    print(json.dumps(score(args.dir), indent=1))


if __name__ == "__main__":
    main()
