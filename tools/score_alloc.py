"""Item 10: offline gate for sensitivity-allocated forward search, as declared in docs/research/log.md.

Declaration: the log entry "Allocation gate declaration" (2026-11-09). Inputs: M1 candidate logs (P4b `m1` seeds
8-12 and the seed 7 logged run; 128 random candidates per 1 s segment, each with its lookahead score) and the A1
profile of the WR lap (tools/polysim/sensitivity.mjs).

Per segment, the improvement of candidate c is max(0, score_0 - score_c), where candidate 0 is the unedited
continuation. Segments whose candidate 0 is not finite are dropped. With N = 128 logged i.i.d. candidates, the expected
best improvement of k < N candidates is exact (without replacement): E_k = sum_j x_(j) C(N - j, k - 1) / C(N, k),
x sorted descending.
G_i(k) = mean of E_k over all logged segments at position i (segment start s0 = 1000 i).

At an equal total of K = 64 candidates per position on average (each k_i in [16, 128]), compare per-pass sums
of G_i(k_i):
  uniform  k_i = 64
  oracle   greedy marginal allocation on G (in-sample: an upper bound)
  sigma    k_i proportional to w_i = (wins_i + 1) / (n_i + 2) from the A1 profile: aligned edit rollouts over grid
           points in [1000 i, 1000 (i + 1)) that finish faster than the WR (wins) out of those that changed the
           transcript (n); clipped to [16, 128] and rescaled to the total
Gate: oracle - uniform >= 8.2 ms (M1 seed SD, seeds 2-6) AND sigma - uniform >= 0.5 (oracle - uniform). Both in
lookahead-score ms per pass, a proxy for lap time. Reported: Spearman rho between w_i and G_i(128).

Usage: .venv/bin/python tools/score_alloc.py --profile runs/research/summer-5/a1/wr.json LOGDIR [LOGDIR ...]
"""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

N = 128
K_MEAN, K_MIN, K_MAX = 64, 16, 128
SEGMENT_MS = 1000
GATE_MS = 8.2
SHARE = 0.5


def best_of_k_weights(n: int) -> np.ndarray:
    """W[k - 1, j - 1] = P(the j-th largest of n values is the best of k draws without replacement)."""
    W = np.zeros((n, n))
    for k in range(1, n + 1):
        logc = math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
        for jj in range(1, n - k + 2):
            W[k - 1, jj - 1] = math.exp(math.lgamma(n - jj + 1) - math.lgamma(k) - math.lgamma(n - jj - k + 2) - logc)
    return W


_WEIGHTS: dict[int, np.ndarray] = {}


def expected_best_all(improvements: np.ndarray) -> np.ndarray:
    """E[max of k draws without replacement] for every k = 1..n."""
    x = np.sort(np.asarray(improvements, dtype=float))[::-1]
    n = len(x)
    if n not in _WEIGHTS:
        _WEIGHTS[n] = best_of_k_weights(n)
    return _WEIGHTS[n] @ x


def expected_best(improvements: np.ndarray, k: int) -> float:
    """E[max of k draws without replacement] from the given values."""
    return float(expected_best_all(improvements)[k - 1])


def curves(log_dirs: list[Path], ks: range) -> tuple[dict[int, np.ndarray], dict[int, int]]:
    sums: dict[int, np.ndarray] = defaultdict(lambda: np.zeros(len(ks)))
    counts: dict[int, int] = defaultdict(int)
    for d in log_dirs:
        for path in sorted(d.glob("worker-*.jsonl")):
            with path.open() as fh:
                for line in fh:
                    seg = json.loads(line)
                    cands = seg["candidates"]
                    if len(cands) != N + 1 or seg["s0"] % SEGMENT_MS:
                        continue
                    base = cands[0][1]
                    if base is None:
                        continue
                    imp = np.array([max(0.0, base - s) if s is not None else 0.0 for _, s in cands[1:]])
                    i = seg["s0"] // SEGMENT_MS
                    sums[i] += expected_best_all(imp)[[k - 1 for k in ks]]
                    counts[i] += 1
    return {i: sums[i] / counts[i] for i in sums}, dict(counts)


def sensitivity_weights(profile: dict, positions: list[int]) -> dict[int, float]:
    col = {c: k for k, c in enumerate(profile["columns"])}
    wins: dict[int, int] = defaultdict(int)
    n: dict[int, int] = defaultdict(int)
    for p in profile["points"]:
        i = p["t"] // SEGMENT_MS
        for r in p["rows"]:
            if r[col["kind"]] == "edit" and r[col["mode"]] == "aligned" and r[col["changed"]] == 1:
                n[i] += 1
                wins[i] += int(r[col["finished"]] == 1 and r[col["delta_ms"]] < 0)
    return {i: (wins[i] + 1) / (n[i] + 2) for i in positions}


def value(G: dict[int, np.ndarray], alloc: dict[int, int]) -> float:
    return float(sum(G[i][alloc[i] - 1] for i in G))


def greedy(G: dict[int, np.ndarray], total: int) -> dict[int, int]:
    alloc = {i: K_MIN for i in G}
    left = total - K_MIN * len(G)
    while left > 0:
        best = max((i for i in G if alloc[i] < K_MAX), key=lambda i: G[i][alloc[i]] - G[i][alloc[i] - 1])
        alloc[best] += 1
        left -= 1
    return alloc


def proportional(weights: dict[int, float], total: int, kmin: int = K_MIN, kmax: int = K_MAX) -> dict[int, int]:
    """k_i = clip(scale * w_i, kmin, kmax); scale by bisection so the sum matches; largest-remainder rounding."""
    keys = sorted(weights)
    w = np.array([weights[i] for i in keys], dtype=float)

    def alloc(scale: float) -> np.ndarray:
        return np.clip(scale * w, kmin, kmax)

    lo, hi = 0.0, kmax / max(w.min(), 1e-12)
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if alloc(mid).sum() < total else (lo, mid)
    raw = alloc(hi)
    k = np.floor(raw).astype(int)
    for idx in np.argsort(-(raw - k)):
        if k.sum() >= total:
            break
        if k[idx] < kmax:
            k[idx] += 1
    return {i: int(x) for i, x in zip(keys, k, strict=True)}


def score(G: dict[int, np.ndarray], weights: dict[int, float]) -> dict:
    total = K_MEAN * len(G)
    uniform = {i: K_MEAN for i in G}
    oracle = greedy(G, total)
    sigma = proportional(weights, total)
    vu, vo, vs = value(G, uniform), value(G, oracle), value(G, sigma)
    from scipy.stats import spearmanr

    keys = sorted(G)
    wv, gv = [weights[i] for i in keys], [G[i][-1] for i in keys]
    rho = float(spearmanr(wv, gv).statistic) if len(set(wv)) > 1 and len(set(gv)) > 1 else math.nan
    return {"positions": len(G), "uniform": vu, "oracle": vo, "sigma": vs,
            "oracle_gain": vo - vu, "sigma_gain": vs - vu,
            "share": (vs - vu) / (vo - vu) if vo > vu else math.nan,
            "pass": bool(vo - vu >= GATE_MS and vs - vu >= SHARE * (vo - vu)),
            "spearman_w_vs_G128": rho, "alloc_oracle": oracle, "alloc_sigma": sigma}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("logs", nargs="+", type=Path)
    args = parser.parse_args()
    G, counts = curves(args.logs, range(1, N + 1))
    weights = sensitivity_weights(json.loads(args.profile.read_text()), sorted(G))
    out = score(G, weights)
    out["segments_per_position"] = counts
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
