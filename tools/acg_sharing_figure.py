"""Show the same eight Desert 1 outcomes grouped by first or last supplier."""

import argparse
from pathlib import Path

import acg_results_figures as gfx
import acg_sharing as sharing
from acg_report_io import require
from acg_sharing_counts import WINDOWS, profile
from matplotlib.patches import Rectangle


def example():
    cases, _ = sharing.evaluate("old")
    trial = cases["desert-1", 7, 0]
    times = [[x.finish for x in group] for group in trial.matrix]
    mask = [[int(x is not None) for x in group] for group in times]
    checked = profile(mask, "A", "B")
    require(WINDOWS == sharing.BLOCKS and (checked["first_two"], checked["last_two"]) == (0, 2), "example")
    return times


def diagram():
    times = example()
    w = gfx.WIDTH * 72
    h = 81
    fig = gfx.plt.figure(figsize=(gfx.WIDTH, h / 72))
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, w), ylim=(0, h))
    ax.axis("off")

    def label(x, y, text, size=7.6, bold=False, white=False):
        ax.text(
            x,
            y,
            text,
            color="white" if white else gfx.INK,
            size=size,
            ha="center",
            va="center",
            weight="bold" if bold else "normal",
        )

    half = w / 2
    for col, (title, shared) in enumerate((("Common first block", "First"), ("Common last block", "Last"))):
        left = col * half
        label(left + half / 2, 75, f"({'ab'[col]}) {title}", size=8.2, bold=True)
        for row, opening in enumerate("AB"):
            label(left + 6, 36 - row * 15, opening, bold=True)
        cell = (half - 26) / 4
        for j, donor in enumerate("AB"):
            start = left + 12 + (2 * cell + 7) * j
            group = [i for i, v in enumerate(WINDOWS) if v[col] == donor]
            label(start + cell, 61, f"{shared} {donor}", bold=True)
            ax.plot([start, start + 2 * cell], [55, 55], lw=0.6, color=gfx.MID)
            for z, key in enumerate(group):
                x = start + z * cell
                label(x + cell / 2, 49, WINDOWS[key])
                for row in range(2):
                    time = times[row][key]
                    y = 36 - row * 15
                    ax.add_patch(
                        Rectangle(
                            (x + 0.45, y - 7), cell - 0.9, 14, linewidth=0, facecolor=gfx.INK if time else "#e4eaee"
                        )
                    )
                    label(x + cell / 2, y, f"{time / 1000:.3f}" if time else "–", size=7.45, white=bool(time))
            a, b = [sum(row[i] is not None for i in group) for row in times]
            label(start + cell, 6, f"{a} × {b} = {a * b}", bold=True)
    return fig


def render(write=False, preview=None):
    gfx.PLOTS["sharing-example"] = diagram
    gfx.render("sharing-example", write, preview)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--preview", type=Path)
    args = p.parse_args()
    render(args.write, args.preview)
