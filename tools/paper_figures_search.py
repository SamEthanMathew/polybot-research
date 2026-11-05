"""Paper figures for M1 vs A0: gain vs simulator ticks, and where on the lap each method gains.

Reads the confirmatory runs (seeds 2-6) and the lap audit (tools/polysim/lap_audit.mjs).
Writes PNGs to docs/research/figures/.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SERIES = {"M1": ("#2a78d6", "m1-c128", "o"), "A0": ("#1baf7a", "a0", "s")}
INK, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e6e5e0", "#fcfcfb"
WR_FRAMES = 49815
SEEDS = range(2, 7)


def gain_curve(trajectory: list[dict], grid: np.ndarray) -> np.ndarray:
    """Best gain over the WR (ms) at each tick of ``grid``."""
    ticks = np.array([p["ticks"] for p in trajectory])
    best = np.minimum.accumulate([p["frames"] for p in trajectory])
    return WR_FRAMES - best[np.searchsorted(ticks, grid, side="right") - 1]


def style(ax) -> None:
    ax.set_facecolor(SURFACE)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=MUTED, length=0)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def curves(study: Path, out: Path) -> None:
    grid = np.linspace(0, 3e9, 601)
    fig, ax = plt.subplots(figsize=(7.5, 4.2), facecolor=SURFACE)
    style(ax)
    for name, (color, prefix, _) in SERIES.items():
        rows = np.array([gain_curve(json.loads((study / f"{prefix}-seed{s}.json").read_text())["trajectory"], grid)
                         for s in SEEDS])
        for row in rows:
            ax.step(grid / 1e9, row, where="post", color=color, alpha=0.25, linewidth=1)
        median = np.median(rows, axis=0)
        ax.step(grid / 1e9, median, where="post", color=color, linewidth=2, label=f"{name} (median of 5 seeds)")
        ax.annotate(f"{name} {median[-1]:.0f} ms", (3, median[-1]), xytext=(6, 0), textcoords="offset points",
                    va="center", color=INK, fontsize=10)
    ax.set_xlim(0, 3)
    ax.set_ylim(bottom=0)
    ax.set_xlabel("Simulator ticks (×10⁹)", color=MUTED)
    ax.set_ylabel("Gain over the WR (ms)", color=MUTED)
    ax.set_title("M1 starts slower, then overtakes bruteforce", color=INK, loc="left", fontsize=12)
    ax.legend(frameon=False, loc="upper left", labelcolor=MUTED)
    fig.tight_layout()
    fig.savefig(out / "m1-vs-a0-gain-vs-ticks.png", dpi=200, facecolor=SURFACE)


def sections(audit_path: Path, out: Path) -> None:
    audit = json.loads(audit_path.read_text())
    fig, ax = plt.subplots(figsize=(7.5, 4.2), facecolor=SURFACE)
    style(ax)
    rng = np.random.default_rng(0)
    for offset, (name, (color, prefix, marker)) in zip((-0.17, 0.17), SERIES.items(), strict=True):
        laps = [lap for lap in audit["laps"] if lap["name"] in {f"{prefix}-seed{s}" for s in SEEDS}]
        gains = np.array([lap["section_gain_ms"] for lap in laps], dtype=float)
        x = np.arange(1, gains.shape[1] + 1) + offset
        ax.scatter(np.repeat(x, len(laps)) + rng.uniform(-0.05, 0.05, gains.size), gains.T.ravel(), s=24, color=color,
                   alpha=0.45, marker=marker, linewidths=0)
        ax.hlines(np.median(gains, axis=0), x - 0.13, x + 0.13, color=color, linewidth=2,
                  label=f"{name} (bar = median of 5 seeds)")
    ax.axhline(0, color=MUTED, linewidth=1)
    ax.set_xticks(range(1, 10))
    ax.set_xlabel("Track section (between checkpoints)", color=MUTED)
    ax.set_ylabel("Section time gained on the WR (ms)", color=MUTED)
    ax.set_title("Bruteforce gains nothing in the first six sections", color=INK, loc="left", fontsize=12)
    ax.legend(frameon=False, loc="upper right", labelcolor=MUTED)
    fig.tight_layout()
    fig.savefig(out / "m1-vs-a0-section-gains.png", dpi=200, facecolor=SURFACE)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--study", type=Path, default=Path("runs/research/summer-5/phase3/study"))
    parser.add_argument("--audit", type=Path, default=Path("runs/research/summer-5/paper/lap_audit.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/research/figures"))
    args = parser.parse_args()
    curves(args.study, args.out)
    sections(args.audit, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
