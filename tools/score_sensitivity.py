"""Score the A1 sensitivity profile (chaos-horizon measurement) as declared in docs/research/log.md.

Declaration: the log entry "A1 declaration" (2026-11-09). Input: one profile from tools/polysim/sensitivity.mjs on the
base lap that the A0 bruteforce runs started from, and those A0 result JSONs (their accepted edits are the test events).

Per grid time t, over edit rollouts that changed the transcript:
  L_open(t)    share of open-loop rollouts that finish within +-20 ms of the base lap (open-loop controllability)
  F_open(t), F_aligned(t)   finish rates (open loop, position-aligned continuation)
  P_improve    share finishing faster than the base lap (reported)
Over the one-tick flips, open loop: D_d(t) = median distance to the base lap at offset d after the perturbation (an
aborted rollout counts as infinitely far; offsets past the end of the lap are dropped), lambda(t) = least-squares slope
of ln D_d over d in seconds (finite D only, >= 2 points), h(t) = the smallest offset with D_d >= 1 m (none: 'beyond').

Primary (P1): AUC of L_open at the window starts of A0's accepted edits against A0's own window-placement distribution
(uniform start, window length uniform in [100, 1500] ms, end 50 ms before the finish), ties counted half. PASS if
AUC >= 0.75 AND the lower end of its 95% cluster-bootstrap CI (resampling A0 seeds, 10,000 resamples, seed 0) > 0.5.
Secondary (S1): pooled over sections 1-6, F_aligned >= 2 x F_open. Reported, not gated: the per-section table,
Spearman rho between section-mean L_open and A0's median section gain, and M1's median section gain against median h.

Usage: .venv/bin/python tools/score_sensitivity.py --profile runs/research/summer-5/a1/wr.json \
           runs/research/summer-5/phase3/study/a0-seed{2..6}.json runs/research/summer-5/seeds10/a0-seed{8..12}.json
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

CONTROL_MS = 20
H_THRESHOLD_M = 1.0
A0_WINDOW_MS = (100, 1500)
A0_END_MARGIN_MS = 50
AUC_BAR = 0.75
FINISH_RATIO_BAR = 2.0
PRE_SECTIONS = 6
BOOT = 10_000
# A1b (log "A1b declaration"): survival statistic and horizon location.
HORIZON_SURVIVAL = 0.05
HORIZON_WINDOW_MS = 2000
# Exploratory lap audit (log 2026-11-05), seeds 2-6, median section gain vs the WR, ms.
A0_SECTION_GAIN = (0, 0, 0, 0, 0, 0, 20, 18, 4)
M1_SECTION_GAIN = (0, 0, 14, 35, -11, -13, 53, 3, 0)


def point_metrics(point: dict, columns: list[str], base_frames: int, offsets: list[int]) -> dict:
    col = {name: i for i, name in enumerate(columns)}
    rows = point["rows"]
    out: dict = {"t": point["t"]}
    for mode in ("open", "aligned"):
        edits = [r for r in rows if r[col["kind"]] == "edit" and r[col["mode"]] == mode and r[col["changed"]] == 1]
        n = len(edits)
        fin = [r for r in edits if r[col["finished"]] == 1]
        out[f"n_{mode}"] = n
        out[f"F_{mode}"] = len(fin) / n if n else math.nan
        out[f"L_{mode}"] = sum(abs(r[col["delta_ms"]]) <= CONTROL_MS for r in fin) / n if n else math.nan
        out[f"P_improve_{mode}"] = sum(r[col["delta_ms"]] < 0 for r in fin) / n if n else math.nan
        # A1b (2026-11-09): an effect that survives = finishes with a non-zero change in lap time.
        out[f"S_{mode}"] = sum(r[col["delta_ms"]] != 0 for r in fin) / n if n else math.nan
    flips = [r for r in rows if r[col["kind"]] == "flip" and r[col["mode"]] == "open"]
    medians = []
    for d in offsets:
        vals = []
        for r in flips:
            if r[col["end"]] + d > base_frames:
                continue
            v = r[col[f"dist_{d}ms"]]
            vals.append(math.inf if v is None else v)
        medians.append(float(np.median(vals)) if vals else math.nan)
    out["D"] = medians
    pts = [(d / 1000, math.log(m)) for d, m in zip(offsets, medians, strict=True) if math.isfinite(m) and m > 0]
    out["lambda"] = float(np.polyfit(*zip(*pts, strict=True), 1)[0]) if len(pts) >= 2 else math.nan
    out["h_ms"] = next((d for d, m in zip(offsets, medians, strict=True)
                        if not math.isnan(m) and m >= H_THRESHOLD_M), None)
    return out


def sections(crossings: list[int], base_frames: int) -> list[int]:
    return [0, *[c for c in crossings if c < base_frames], base_frames]


def section_of(t: int, bounds: list[int]) -> int:
    for k in range(len(bounds) - 1):
        if t < bounds[k + 1]:
            return k + 1
    return len(bounds) - 1


def null_weights(times: np.ndarray, base_frames: int) -> np.ndarray:
    """Probability mass of A0's window start near each grid time (uniform start, uniform window length)."""
    lengths = np.arange(A0_WINDOW_MS[0], A0_WINDOW_MS[1] + 1)
    latest = base_frames - A0_END_MARGIN_MS - lengths
    step = times[1] - times[0] if len(times) > 1 else 1
    w = np.array([np.mean(np.where(t <= latest, step / latest, 0.0)) for t in times])
    return w / w.sum()


def weighted_auc(events: np.ndarray, null_values: np.ndarray, null_w: np.ndarray) -> float:
    """P(event value > null value) + 0.5 P(tie), null drawn with weights."""
    if len(events) == 0:
        return math.nan
    gt = (events[:, None] > null_values[None, :]).astype(float)
    eq = (events[:, None] == null_values[None, :]).astype(float)
    return float(((gt + 0.5 * eq) @ null_w).mean())


def accepted_windows(report: dict) -> list[int]:
    return [p["window"][0] for p in report["trajectory"][1:] if "window" in p]


def nearest_index(times: np.ndarray, t: int) -> int:
    return int(np.clip(np.rint((t - times[0]) / (times[1] - times[0])), 0, len(times) - 1))


def score(profile: dict, a0_reports: dict[int, dict], seed: int = 0) -> dict:
    base_frames = profile["base_frames"]
    for s, r in a0_reports.items():
        if r["base_frames"] != base_frames:
            raise ValueError(f"A0 seed {s} started from {r['base_frames']}, profile base is {base_frames}")
        if r["params"]["window_ms"] != list(A0_WINDOW_MS):
            raise ValueError(f"A0 seed {s} has window_ms {r['params']['window_ms']}")
    offsets = profile["params"]["offsetsMs"]
    metrics = [point_metrics(p, profile["columns"], base_frames, offsets) for p in profile["points"]]
    times = np.array([m["t"] for m in metrics])
    l_open = np.array([m["L_open"] for m in metrics])
    l_open = np.where(np.isnan(l_open), 0.0, l_open)
    null_w = null_weights(times, base_frames)
    events = {s: np.array([l_open[nearest_index(times, w)] for w in accepted_windows(r)])
              for s, r in a0_reports.items()}
    pooled = np.concatenate(list(events.values())) if events else np.array([])
    auc = weighted_auc(pooled, l_open, null_w)
    rng = np.random.default_rng(seed)
    keys = sorted(events)
    boots = []
    for _ in range(BOOT):
        pick = rng.choice(keys, size=len(keys), replace=True)
        sample = np.concatenate([events[k] for k in pick])
        boots.append(weighted_auc(sample, l_open, null_w))
    lo, hi = (float(x) for x in np.nanpercentile(boots, [2.5, 97.5]))
    bounds = sections(profile["crossings"], base_frames)
    per_section = []
    for k in range(1, len(bounds)):
        ms = [m for m in metrics if section_of(m["t"], bounds) == k]
        if not ms:
            continue
        hs = [m["h_ms"] for m in ms if m["h_ms"] is not None]
        lam = [m["lambda"] for m in ms if not math.isnan(m["lambda"])]
        n_open = sum(m["n_open"] for m in ms)
        n_al = sum(m["n_aligned"] for m in ms)
        per_section.append({
            "section": k, "points": len(ms),
            "L_open": float(np.nanmean([m["L_open"] for m in ms])),
            "F_open": sum(m["F_open"] * m["n_open"] for m in ms if m["n_open"]) / n_open if n_open else math.nan,
            "F_aligned": (sum(m["F_aligned"] * m["n_aligned"] for m in ms if m["n_aligned"]) / n_al
                          if n_al else math.nan),
            "P_improve_open": float(np.nanmean([m["P_improve_open"] for m in ms])),
            "P_improve_aligned": float(np.nanmean([m["P_improve_aligned"] for m in ms])),
            "median_lambda": float(np.median(lam)) if lam else math.nan,
            "median_h_ms": float(np.median(hs)) if hs else None, "share_h_beyond": 1 - len(hs) / len(ms),
            "a0_events": int(sum(section_of(w, bounds) == k
                                 for r in a0_reports.values() for w in accepted_windows(r))),
        })
    pre = [m for m in metrics if section_of(m["t"], bounds) <= PRE_SECTIONS]
    fo = sum(m["F_open"] * m["n_open"] for m in pre if m["n_open"]) / max(1, sum(m["n_open"] for m in pre))
    fa = sum(m["F_aligned"] * m["n_aligned"] for m in pre if m["n_aligned"]) / max(1, sum(m["n_aligned"] for m in pre))
    ratio = fa / fo if fo > 0 else math.inf
    report = {
        "P1": {"auc": auc, "ci95": [lo, hi], "events": int(len(pooled)), "seeds": keys,
               "pass": bool(auc >= AUC_BAR and lo > 0.5)},
        "S1": {"F_open_pre": fo, "F_aligned_pre": fa, "ratio": ratio, "pass": bool(ratio >= FINISH_RATIO_BAR)},
        "per_section": per_section,
    }
    if len(per_section) == len(A0_SECTION_GAIN):
        from scipy.stats import spearmanr

        report["reported"] = {
            "spearman_L_open_vs_A0_gain": float(
                spearmanr([s["L_open"] for s in per_section], A0_SECTION_GAIN).statistic),
            "M1_gain_vs_median_h": list(zip(M1_SECTION_GAIN, [s["median_h_ms"] for s in per_section], strict=True)),
        }
    return report


def survival_curve(profile: dict) -> tuple[np.ndarray, np.ndarray]:
    offsets = profile["params"]["offsetsMs"]
    metrics = [point_metrics(p, profile["columns"], profile["base_frames"], offsets) for p in profile["points"]]
    times = np.array([m["t"] for m in metrics])
    surv = np.array([m["S_open"] for m in metrics])
    return times, np.where(np.isnan(surv), 0.0, surv)


def horizon_remaining_s(profile: dict) -> float | None:
    """Remaining lap time (s) at the first t whose next 2 s of grid points average S_open >= 5%; None if never."""
    times, surv = survival_curve(profile)
    for t in times:
        window = surv[(times >= t) & (times < t + HORIZON_WINDOW_MS)]
        if len(window) and window.mean() >= HORIZON_SURVIVAL:
            return (profile["base_frames"] - int(t)) / 1000
    return None


def score_survival(profile: dict, a0_reports: dict[int, dict], seed: int = 0) -> dict:
    """A1b: AUC of S_open at A0's accepted window starts against A0's window-start distribution (same bar as P1)."""
    base_frames = profile["base_frames"]
    for s, r in a0_reports.items():
        if r["base_frames"] != base_frames:
            raise ValueError(f"A0 seed {s} started from {r['base_frames']}, profile base is {base_frames}")
    times, surv = survival_curve(profile)
    null_w = null_weights(times, base_frames)
    events = {s: np.array([surv[nearest_index(times, w)] for w in accepted_windows(r)]) for s, r in a0_reports.items()}
    pooled = np.concatenate(list(events.values())) if events else np.array([])
    auc = weighted_auc(pooled, surv, null_w)
    rng = np.random.default_rng(seed)
    keys = sorted(events)
    boots = []
    for _ in range(BOOT):
        pick = rng.choice(keys, size=len(keys), replace=True)
        boots.append(weighted_auc(np.concatenate([events[k] for k in pick]), surv, null_w))
    lo, hi = (float(x) for x in np.nanpercentile(boots, [2.5, 97.5]))
    return {"auc": auc, "ci95": [lo, hi], "events": int(len(pooled)), "pass": bool(auc >= AUC_BAR and lo > 0.5),
            "horizon_remaining_s": horizon_remaining_s(profile)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("a0", nargs="+", type=Path)
    args = parser.parse_args()
    profile = json.loads(args.profile.read_text())
    reports = {}
    for path in args.a0:
        r = json.loads(path.read_text())
        if r["final_verification"]["ok"] is not True:
            raise ValueError(f"{path} failed verification")
        reports[r["seed"]] = r
    print(json.dumps(score(profile, reports), indent=1))


if __name__ == "__main__":
    main()
