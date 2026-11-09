"""Score the lap-quality horizon test as declared in docs/research/log.md.

Declaration: log entry "Lap-quality horizon declaration" (2026-11-09).

Laps (fixed by rule): Summer 5 leaderboard top-50 positions 2, 5, 8, ..., 50 (17 laps) plus PolyTAS Summer 5
position 2 (49.763 s): 18 laps, none profiled before. Each gets an open-loop A1 profile (A1 settings, seed 1,
--modes open), which gives the same open rows as the full profile.

Per lap: R = remaining lap time at the horizon (score_sensitivity.horizon_remaining_s; 0 if survival never reaches
5%), lam = median of the per-point divergence rate over the lap, E = lam * R (e-folds of divergence the remaining lap
allows at the horizon).

H1 (primary): Spearman rho(lap frames, R) >= 0.5 AND one-sided permutation p < 0.05 (100,000 permutations, seed 0).
    Slower laps have their horizon earlier (more lap remaining).
H2 (mechanism, constant divergence budget; tested only if H1 passes): CV(E) < CV(R) AND CV(E) <= 0.25.
    The horizon is where a fixed number of e-folds remains, so laps differ in R because they differ in lam.
Reported: rho(frames, lam), the same statistics pooled with the three laps profiled before (49.815, 49.691, 49.577).

Usage: .venv/bin/python tools/score_lapquality.py [--dir runs/research/summer-5/lapquality]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
spec = importlib.util.spec_from_file_location("score_sensitivity", HERE / "score_sensitivity.py")
ss = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ss)

LEADERBOARD_POSITIONS = tuple(range(2, 51, 3))
TAS_POSITIONS = (2,)
RHO_BAR = 0.5
P_BAR = 0.05
CV_BAR = 0.25
PERMUTATIONS = 100_000
PREVIOUS = ("runs/research/summer-5/a1/wr.json", "runs/research/summer-5/a1/m1-49691.json",
            "runs/research/summer-5/tas-start/a1-profile-49577.json")


def lap_names() -> list[str]:
    return [f"lb-pos{p}" for p in LEADERBOARD_POSITIONS] + [f"tas-pos{p}" for p in TAS_POSITIONS]


def lap_stats(profile: dict) -> dict:
    cols, frames, offsets = profile["columns"], profile["base_frames"], profile["params"]["offsetsMs"]
    lams = [ss.point_metrics(p, cols, frames, offsets)["lambda"] for p in profile["points"]]
    lams = [x for x in lams if math.isfinite(x)]
    r = ss.horizon_remaining_s(profile)
    r = 0.0 if r is None else r
    lam = float(np.median(lams)) if lams else math.nan
    return {"frames": frames, "R": r, "lam": lam, "E": lam * r}


def _rank(x: np.ndarray) -> np.ndarray:
    from scipy.stats import rankdata

    return rankdata(x)


def spearman_one_sided(x, y, seed: int = 0) -> tuple[float, float]:
    rx, ry = _rank(np.asarray(x, float)), _rank(np.asarray(y, float))
    rx, ry = rx - rx.mean(), ry - ry.mean()
    denom = math.sqrt((rx**2).sum() * (ry**2).sum())
    if denom == 0:
        return math.nan, 1.0
    rho = float((rx * ry).sum() / denom)
    rng = np.random.default_rng(seed)
    perm = np.array([rng.permutation(ry) for _ in range(PERMUTATIONS)])
    null = (perm @ rx) / denom
    return rho, float((1 + (null >= rho - 1e-12).sum()) / (PERMUTATIONS + 1))


def cv(x) -> float:
    x = np.asarray(x, float)
    return float(x.std(ddof=1) / x.mean()) if x.mean() > 0 else math.nan


def analyse(stats: list[dict], seed: int = 0) -> dict:
    frames = [s["frames"] for s in stats]
    rs, es, lams = [s["R"] for s in stats], [s["E"] for s in stats], [s["lam"] for s in stats]
    rho, p = spearman_one_sided(frames, rs, seed)
    rho_lam, _ = spearman_one_sided(frames, lams, seed)
    cv_r, cv_e = cv(rs), cv(es)
    return {"n": len(stats), "rho_frames_R": rho, "p_one_sided": p,
            "H1": bool(rho >= RHO_BAR and p < P_BAR),
            "cv_R": cv_r, "cv_E": cv_e, "H2": bool(rho >= RHO_BAR and p < P_BAR and cv_e < cv_r and cv_e <= CV_BAR),
            "rho_frames_lam": rho_lam}


def score(directory: Path, previous: list[dict] | None = None) -> dict:
    stats = {}
    for name in lap_names():
        stats[name] = lap_stats(json.loads((directory / f"{name}.json").read_text()))
    out = {"laps": stats, "declared": analyse(list(stats.values()))}
    if previous:
        out["reported_pooled_with_previous"] = analyse(list(stats.values()) + previous)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dir", type=Path, default=Path("runs/research/summer-5/lapquality"))
    args = parser.parse_args()
    prev = [lap_stats(json.loads(Path(p).read_text())) for p in PREVIOUS if Path(p).exists()]
    print(json.dumps(score(args.dir, prev), indent=1))


if __name__ == "__main__":
    main()
