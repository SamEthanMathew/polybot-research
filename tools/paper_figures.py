"""Paper figures: chaos horizon (where search improvements land) and repair finish rate / cost by section.

Reads Phase 2 bruteforce runs and Phase 3 pilot results under runs/research/summer-5/ and writes
PNGs to docs/research/figures/.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

WR_CHECKPOINTS_S = [7.622, 13.234, 17.381, 23.224, 26.440, 34.244, 44.439, 48.232]
LAP_S = 49.815


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runs", type=Path, default=Path("runs/research/summer-5"))
    parser.add_argument("--out", type=Path, default=Path("docs/research/figures"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    # Figure: chaos horizon.
    starts = []
    for path in sorted((args.runs / "phase2").glob("bf-uniform-seed*.json")):
        run = json.loads(path.read_text(encoding="utf-8"))
        starts += [p["window"][0] / 1000 for p in run["trajectory"][1:]]
    pilots = {name: json.loads((args.runs / "phase3" / f"{name}.json").read_text(encoding="utf-8"))
              for name in ("pilot_v1", "pilot_v1b", "pilot_v1c") if (args.runs / "phase3" / f"{name}.json").exists()}
    fig, ax = plt.subplots(2, 1, figsize=(10, 6.5), sharex=True, gridspec_kw={"height_ratios": [1, 1.2]})
    ax[0].hist(starts, bins=np.arange(0, LAP_S + 1, 1.0), color="#E2590F")
    ax[0].set_ylabel("accepted improvements")
    ax[0].set_title("Bruteforce with uniformly placed windows (5 seeds × 3×10⁸ ticks): where improvements start")
    bounds = [0, *WR_CHECKPOINTS_S, LAP_S]
    centres = [(bounds[k] + bounds[k + 1]) / 2 for k in range(len(bounds) - 1)]
    styles = {("pilot_v1", "r0"): ("open-loop replay", "#7A8A83", "o"),
              ("pilot_v1", "r1"): ("position-aligned replay", "#3559C7", "s"),
              ("pilot_v1", "r2"): ("local repair after edit", "#8E5BD0", "^"),
              ("pilot_v1", "r3"): ("rolling repair (V1)", "#E2590F", "D"),
              ("pilot_v1b", "r3"): ("rolling repair, richer state (V1b)", "#12855A", "P"),
              ("pilot_v1c", "r4"): ("retrieval repair, nearest human lap (V1c)", "#B08800", "X")}
    for (pilot, method), (label, color, marker) in styles.items():
        if pilot not in pilots:
            continue
        rates = []
        for k in range(1, len(bounds)):
            s = pilots[pilot]["by_section"].get(str(k), {}).get(method)
            rates.append(s["finish_rate"] if s and s["edits"] else np.nan)
        ax[1].plot(centres, np.array(rates, dtype=float) * 100, marker=marker, color=color, label=label)
    ax[1].set_ylabel("edits finishing (%)")
    ax[1].set_xlabel("lap time of the edit (s), WR checkpoints dashed")
    ax[1].set_title("Random input edits: share that still finish after each repair method")
    ax[1].legend(fontsize=8, loc="upper left")
    for a in ax:
        for c in WR_CHECKPOINTS_S:
            a.axvline(c, color="0.6", lw=0.6, ls="--")
    fig.tight_layout()
    fig.savefig(args.out / "chaos-horizon.png", dpi=140)

    # Figure: repair cost distribution.
    fig, ax = plt.subplots(figsize=(8, 4))
    for name, color, file in (("pilot_v1", "#E2590F", "pilot_v1_decompose.json"),
                              ("pilot_v1b", "#12855A", "pilot_v1b_decompose.json"),
                              ("pilot_v1c", "#B08800", "pilot_v1c_decompose_r4.json")):
        path = args.runs / "phase3" / file
        if not path.exists():
            continue
        rows = json.loads(path.read_text(encoding="utf-8"))
        cost = [r["repair_cost_ms"] for r in rows if r["repair_cost_ms"] is not None and r["section"] <= 7]
        if cost:
            ax.hist(np.clip(cost, -50, 1500), bins=40, alpha=0.6, color=color,
                    label=f"{name.replace('pilot_', '').upper()} (n={len(cost)}, median {np.median(cost):.0f} ms)")
    ax.set_xlabel("repair cost: finish delta − edit's own lag (ms), sections 1–7")
    ax.set_ylabel("edits")
    ax.legend()
    fig.tight_layout()
    fig.savefig(args.out / "repair-cost.png", dpi=140)
    print("wrote", args.out / "chaos-horizon.png", args.out / "repair-cost.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
