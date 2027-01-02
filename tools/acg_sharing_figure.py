"""Draw the Desert 1 example and the paired comparison across three sets."""

import argparse
from pathlib import Path

import acg_joint_finishes as joint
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


def paired_summary():
    """Count each eligible pair once under each two-block restriction."""
    rows = joint.summarize(list(joint.collect()))[:3]
    require(
        [(v["panel"], v["first"], v["last"], v["lost"]) for v in rows]
        == [("Five", 30, 109, 0), ("Nine", 15, 37, 0), ("Fresh R0", 7, 31, 0)],
        "unexpected paired comparison",
    )
    height = 87
    fig = gfx.plt.figure(figsize=(gfx.WIDTH, height / 72))
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, gfx.WIDTH * 72), ylim=(height, 0))
    ax.axis("off")

    def text(x, y, value, align="center", bold=False, size=7.7, color=gfx.INK):
        ax.text(
            x,
            y,
            str(value),
            ha=align,
            va="center",
            fontsize=size,
            color=color,
            weight="bold" if bold else "normal",
            zorder=4,
        )

    def symbol(x, y, filled):
        ax.plot(
            x,
            y,
            "o" if filled else "s",
            ms=5.2 if filled else 4.55,
            mfc=gfx.INK if filled else "white",
            mec=gfx.INK,
            mew=0.95,
            zorder=3,
        )

    # Both flanks use counts of pairs. Only the middle plot converts to percentages.
    x0, span = 121, 102
    text(76, 6, "Best shared", bold=True)
    text(173, 6, "Both finish", bold=True)
    text(290, 6, "Chosen in advance", bold=True)
    for start, stop in ((48, 104), (119, 225), (237, 344)):
        ax.plot([start, stop], [13, 13], lw=0.6, color=gfx.MID)
    for v in (0, 25, 50, 75, 100):
        x = x0 + span * v / 100
        ax.plot([x, x], [19, 72], lw=0.52, color="#c1ccd1")
        text(x, 81, f"{v}%", size=7.25, color="#39454c")
    text(1, 21, "Set", align="left", bold=True)
    text(32.5, 21, "Pairs", bold=True)
    for x, name, filled in ((50, "First", False), (82, "Last", True)):
        symbol(x, 21, filled)
        text(x + 5, 21, name, align="left", bold=True, size=7.4)
    names = ("Own", "Coin", "Fast", "Probe")
    positions = (247, 274, 301, 332)
    for x, name in zip(positions, names, strict=True):
        text(x, 21, name, bold=True)
    for i, row in enumerate(rows):
        y = 36 + 15.5 * i
        n = row["pairs"]
        a, b = x0 + span * row["first"] / n, x0 + span * row["last"] / n
        text(1, y, row["panel"].removesuffix(" R0"), align="left", bold=True)
        text(32.5, y, n)
        text(63, y, row["first"])
        text(92, y, row["last"], bold=True)
        ax.plot([a, b], [y, y], lw=1.35, color=gfx.MID)
        symbol(a, y, False)
        symbol(b, y, True)
        values = (row["own"], f"{row['coin_halves'] / 2:g}", row["fast"], row["probe"])
        for x, v in zip(positions, values, strict=True):
            text(x, y, v)
    return fig


def render(write=False, preview=None):
    gfx.PLOTS["sharing-example"] = diagram
    gfx.PLOTS["paired-summary"] = paired_summary
    gfx.render("sharing-example", write, preview)
    gfx.render("paired-summary", write, preview)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--preview", type=Path)
    args = p.parse_args()
    render(args.write, args.preview)
