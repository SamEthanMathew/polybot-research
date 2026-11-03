"""Track coordinates, split times and racing-line analysis across recorded laps.

The reference line is the world-record path resampled by arc length. Every
lap is projected onto it to get progress ``s`` (m), signed lateral offset ``d``
(m, positive = left of the reference) and height difference ``h`` (m). Using
one human path as the reference is a simplification: where another run takes
a genuinely different route, its ``d`` becomes large and the projection is
less meaningful (flagged by ``max_abs_d``).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import stats

WORLD_UP = np.array([0.0, 1.0, 0.0])
# Beyond this lateral distance from the reference a run is treated as taking a
# different route; its progress is still the nearest windowed reference sample.
OFF_ROUTE_M = 20.0


@dataclass
class Reference:
    points: np.ndarray  # (m, 3)
    s: np.ndarray  # (m,)
    tangent: np.ndarray  # (m, 3)
    left: np.ndarray  # (m, 3) horizontal left normal

    @property
    def length(self) -> float:
        return float(self.s[-1])


def build_reference(path: np.ndarray, spacing: float = 0.5) -> Reference:
    seg = np.linalg.norm(np.diff(path, axis=0), axis=1)
    s_raw = np.concatenate([[0.0], np.cumsum(seg)])
    s = np.arange(0.0, s_raw[-1], spacing)
    points = np.stack([np.interp(s, s_raw, path[:, k]) for k in range(3)], axis=1)
    tangent = np.gradient(points, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    left = np.cross(WORLD_UP, tangent)
    norm = np.linalg.norm(left, axis=1, keepdims=True)
    left = np.where(norm > 1e-6, left / np.maximum(norm, 1e-9), [1.0, 0.0, 0.0])
    return Reference(points, s, tangent, left)


def project(ref: Reference, pos: np.ndarray, *, back: float = 5.0, ahead: float = 40.0) -> dict:
    """Project positions onto the reference, searching only reference samples within
    [-back, +ahead] metres of the previous progress. The window prevents jumps to
    other parts of the track that pass nearby (e.g. the finish area near the start)."""
    n = len(pos)
    index = np.empty(n, dtype=np.int64)
    spacing = float(ref.s[1] - ref.s[0])
    lo_off, hi_off = int(back / spacing), int(ahead / spacing)
    current = 0
    for i in range(n):
        lo = max(0, current - lo_off)
        hi = min(len(ref.s), current + hi_off + 1)
        window = ref.points[lo:hi] - pos[i]
        current = lo + int(np.argmin(np.einsum("ij,ij->i", window, window)))
        index[i] = current
    offset = pos - ref.points[index]
    s = ref.s[index] + np.sum(offset * ref.tangent[index], axis=1)
    d = np.sum(offset * ref.left[index], axis=1)
    h = offset[:, 1]
    return {"s": s, "s_mono": np.maximum.accumulate(s), "d": d, "h": h, "index": index,
            "off_route": np.abs(d) > OFF_ROUTE_M}


def time_at(s_mono: np.ndarray, t: np.ndarray, grid: np.ndarray) -> np.ndarray:
    """Time each lap first reaches each grid progress value."""
    unique_s, first = np.unique(s_mono, return_index=True)
    return np.interp(grid, unique_s, t[first], left=np.nan, right=np.nan)


def bin_means(values: np.ndarray, s: np.ndarray, edges: np.ndarray) -> np.ndarray:
    which = np.digitize(s, edges) - 1
    out = np.full(len(edges) - 1, np.nan)
    valid = (which >= 0) & (which < len(out))
    sums = np.bincount(which[valid], weights=values[valid], minlength=len(out))
    counts = np.bincount(which[valid], minlength=len(out))
    np.divide(sums, counts, out=out, where=counts > 0)
    return out


def benjamini_hochberg(p: np.ndarray) -> np.ndarray:
    p = np.asarray(p, dtype=float)
    q = np.full_like(p, np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return q
    order = np.argsort(p[ok])
    ranked = p[ok][order] * ok.sum() / (np.arange(ok.sum()) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(ok.sum())
    out[order] = np.minimum(ranked, 1.0)
    q[ok] = out
    return q


def line_choice(features: np.ndarray, downstream: np.ndarray, entry_speed: np.ndarray,
                pace_elsewhere: np.ndarray | None = None) -> dict:
    """Per-bin association between a line feature and downstream time across runs.

    features, downstream, entry_speed, pace_elsewhere: (runs, bins). ``pace_elsewhere``
    is each run's lap time outside the downstream window; controlling for it
    removes "faster drivers differ everywhere" confounding. Returns the partial
    Spearman correlation (rank residuals after both covariates), its p-value,
    Benjamini-Hochberg q-values and an OLS slope (seconds per unit of feature).
    Observational only: causal effects need simulator counterfactuals.
    """
    bins = features.shape[1]
    rho = np.full(bins, np.nan)
    p = np.full(bins, np.nan)
    slope = np.full(bins, np.nan)
    for b in range(bins):
        x, y, v = features[:, b], downstream[:, b], entry_speed[:, b]
        covariates = [v] if pace_elsewhere is None else [v, pace_elsewhere[:, b]]
        ok = np.isfinite(x) & np.isfinite(y) & np.all([np.isfinite(c) for c in covariates], axis=0)
        if ok.sum() < 10 or np.std(x[ok]) < 1e-6:
            continue
        ranks = [stats.rankdata(a[ok]) for a in (x, y, *covariates)]
        base = np.column_stack([np.ones(ok.sum()), *ranks[2:]])
        rx = ranks[0] - base @ np.linalg.lstsq(base, ranks[0], rcond=None)[0]
        ry = ranks[1] - base @ np.linalg.lstsq(base, ranks[1], rcond=None)[0]
        if np.std(rx) < 1e-9 or np.std(ry) < 1e-9:
            continue
        rho[b], p[b] = stats.pearsonr(rx, ry)
        design = np.column_stack([np.ones(ok.sum()), x[ok], *[c[ok] for c in covariates]])
        coef, *_ = np.linalg.lstsq(design, y[ok], rcond=None)
        slope[b] = coef[1]
    return {"rho": rho, "p": p, "q": benjamini_hochberg(p), "slope_s_per_m": slope}


def deviations(d_bins: np.ndarray, edge_times: np.ndarray, *, threshold: float = 1.5, min_bins: int = 4,
               follow_bins: int = 10) -> list[dict]:
    """Sustained departures from the median line and the time each run gained.

    d_bins: (runs, bins) mean lateral offset. edge_times: (runs, bins + 1) time at
    each bin edge. Gain covers the deviation plus ``follow_bins`` afterwards (so
    a line that sets up a faster exit is credited) and is positive when the run
    was faster than the median of all runs over the same stretch.
    """
    median_d = np.nanmedian(d_bins, axis=0)
    rows = []
    n_edges = edge_times.shape[1]
    for r in range(d_bins.shape[0]):
        delta = d_bins[r] - median_d
        mask = np.abs(np.nan_to_num(delta)) > threshold
        edges = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
        for start, end in zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1), strict=True):
            if end - start < min_bins:
                continue
            stop = min(end + follow_bins, n_edges - 1)
            span = edge_times[:, stop] - edge_times[:, start]
            if not np.isfinite(span[r]):
                continue
            rows.append({"run_index": r, "bin_start": int(start), "bin_end": int(end), "bin_eval_end": int(stop),
                         "mean_offset_from_median_m": float(np.nanmean(delta[start:end])),
                         "time_gain_s": float(np.nanmedian(span) - span[r])})
    return rows
