"""Summarise Phase 2 bruteforce runs: improvement per arm and seed, trajectories, acceptance locations.

Reads runs/research/summer-5/phase2/bf-*.json (tools/polysim/bruteforce.mjs) and splice.json
(tools/polysim/splice.mjs); writes summary.json and plots next to them.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

TICKS_PER_THREAD_HOUR = 90_000 * 3600  # measured single-thread rate (Phase 0)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=Path("runs/research/summer-5/phase2"))
    args = parser.parse_args()
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(args.dir.glob("bf-*-seed*.json"))]
    arms: dict[str, list[dict]] = defaultdict(list)
    for run in runs:
        arms[run["arm"]].append(run)

    summary: dict[str, object] = {"arms": {}}
    rng = np.random.default_rng(0)
    fig, ax = plt.subplots(1, len(arms) or 1, figsize=(6 * max(1, len(arms)), 4.5), sharey=True, squeeze=False)
    for col, (arm, items) in enumerate(sorted(arms.items())):
        gains = np.array([r["improvement_ms"] for r in items], dtype=float)
        boots = [np.median(rng.choice(gains, len(gains))) for _ in range(5000)] if len(gains) else [np.nan]
        accepted = [p for r in items for p in r["trajectory"][1:]]
        stats = defaultdict(int)
        for r in items:
            for k, v in r["candidate_stats"].items():
                stats[k] += v
        ticks = sum(r["ticks"] for r in items)
        summary["arms"][arm] = {
            "seeds": [r["seed"] for r in items],
            "improvement_ms_per_seed": gains.tolist(),
            "median_improvement_ms": float(np.median(gains)) if len(gains) else None,
            "bootstrap95_median_ms": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
            "best_frames": int(min(r["final_frames"] for r in items)),
            "all_final_verified": all(r["final_verification"]["ok"] for r in items),
            "ticks_total": ticks,
            "thread_hours": ticks / TICKS_PER_THREAD_HOUR,
            "ms_per_thread_hour": float(gains.sum() / (ticks / TICKS_PER_THREAD_HOUR)) if ticks else None,
            "accepted_improvements": len(accepted),
            "accepted_window_starts_ms": sorted(p["window"][0] for p in accepted),
            "candidates": stats["candidates"],
            "pruned": stats["aborted"],
            "prune_rate": stats["aborted"] / stats["candidates"] if stats["candidates"] else None,
            "improvements_per_10k_candidates": 1e4 * len(accepted) / stats["candidates"]
            if stats["candidates"]
            else None,
        }
        for r in items:
            t = [p["ticks"] / 1e6 for p in r["trajectory"]] + [r["ticks"] / 1e6]
            f = [p["frames"] for p in r["trajectory"]] + [r["final_frames"]]
            ax[0][col].step(t, f, where="post", label=f"seed {r['seed']}")
        ax[0][col].set_title(arm)
        ax[0][col].set_xlabel("simulator ticks (millions)")
        ax[0][col].legend(fontsize=7)
    ax[0][0].set_ylabel("best verified lap (ms)")
    fig.tight_layout()
    fig.savefig(args.dir / "trajectories.png", dpi=120)

    splice_path = args.dir / "splice.json"
    if splice_path.exists():
        splice = json.loads(splice_path.read_text(encoding="utf-8"))
        by_section = defaultdict(lambda: {"splices": 0, "finished": 0, "faster": 0})
        for row in splice["rows"]:
            s = by_section[row["section"]]
            s["splices"] += 1
            s["finished"] += int(row["finished"])
            s["faster"] += int(bool(row["finished"]) and row["delta_vs_base_ms"] < 0)
        summary["splice"] = {
            "best": splice["best"] and {k: splice["best"][k] for k in ("frames", "section", "donor")},
            "ticks": splice["ticks"],
            "by_section": dict(sorted(by_section.items())),
        }
    (args.dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=1)[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
