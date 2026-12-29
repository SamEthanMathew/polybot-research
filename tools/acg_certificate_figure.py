"""Verified pairs versus a common work cap when discovery itself is charged."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import acg_certificate as study
import acg_results_figures as gfx
from acg_report_io import OUT, read, require
from matplotlib.lines import Line2D
from matplotlib.patches import Patch


def series(folder=OUT / "layouts", *, percentages=True):
    sets = defaultdict(list)
    summary = read(folder / "certificate-summary.json")
    with (folder / "certificate-caps.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            require(row["unit"] in study.UNITS, "unknown allowance")
            if row["unit"] == "cost":
                sets[row["panel"]].append(row)
    check = set(study.PANELS)
    require(check == set(sets) == set(summary), "cohort coverage")
    curves = {}
    for name, n in study.PANELS.items():
        points = sets[name]
        grid = [int(row["cap"]) for row in points]
        require(grid[0] == 0 and grid == sorted(set(grid)) and grid[-1] < 110_000_000, "budget scale")
        curves[name] = {"x": [v / 1e6 for v in grid] + [110]}
        for k in study.SLOTS:
            slot = k.lower()
            series = []
            count = summary[name][k]["yes"]["n"]
            for col in ("speed_" + slot + "_lo", slot + "_main", "speed_" + slot + "_hi"):
                y = [int(row[col]) for row in points]
                require(y[0] == 0 and y == sorted(y) and y[-1] == count <= n, "changed positive counts")
                series.append([v * 100 / n for v in y + [count]] if percentages else y + [count])
            require(all(a <= b <= c for a, b, c in zip(*series, strict=True)), "main outside band")
            curves[name][k] = series
        delta = min(int(t["speed_last_lo"]) - int(t["speed_first_hi"]) for t in points)
        require(delta == summary[name]["orders"]["cost"]["speed"]["low"], "band reversal mismatch")
    return curves


def diagram():
    curves = series()
    fig = gfx.plt.figure(figsize=(464 / 72, 253 / 72))
    axes = fig.subplots(2, 3)
    fig.subplots_adjust(left=0.069, bottom=0.14, top=0.83, right=0.994, wspace=0.247, hspace=0.56)
    colours = {"First": ("#8a3906", "#f1cca6", "--"), "Last": ("#005962", "#add6d8", "-")}
    handles = []
    for key, (edge, fill, style) in colours.items():
        handles.extend(
            [
                Line2D([], [], lw=1.5, color=edge, ls=style, label=key),
                Patch(facecolor=fill, edgecolor=edge, lw=0.35, label=key + " range"),
            ]
        )
    fig.legend(
        handles=handles,
        ncol=4,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.987),
        fontsize=8.6,
        columnspacing=2.2,
        handletextpad=0.55,
        handlelength=2.3,
    )
    for ax, (name, points) in zip(axes.flat, curves.items(), strict=True):
        for k in ("Last", "First"):
            edge, fill, style = colours[k]
            lo, main, hi = points[k]
            x = points["x"]
            ax.fill_between(x, lo, hi, step="post", lw=0.35, facecolor=fill, edgecolor=edge, alpha=0.83)
            ax.step(x, main, where="post", lw=1.35, ls=style, color=edge, zorder=5)
        label = "Fresh " + name if name.startswith("R") else name
        ax.set_title(f"{label} · {study.PANELS[name]} pairs", fontsize=8, pad=4)
        ax.set(xticks=[0, 25, 50, 75, 100], yticks=[0, 50, 100], xlim=(0, 110), ylim=(0, 100))
        ax.grid(axis="y", color="#c3d3d8", lw=0.54)
        ax.tick_params(axis="both", labelsize=7.1, pad=1.6)
        ax.tick_params(axis="y", length=0)
        ax.spines["left"].set_visible(False)
        ax.spines["bottom"].set_color("#899da5")
    fig.text(0.5, 0.01, "Step allowance per pair (millions)", ha="center", va="bottom", fontsize=8.2)
    fig.text(0.001, 0.5, "Pairs finishing both (%)", ha="left", va="center", rotation=90, fontsize=8.2)
    return fig


def render(write=False, preview=None):
    gfx.PLOTS["certificate"] = diagram
    gfx.render("certificate", write, preview)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--preview", type=Path)
    args = parser.parse_args()
    render(args.write, args.preview)
