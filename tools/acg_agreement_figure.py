"""Main-article figure for changing the required positions and paying to find joint successes."""

import argparse
from pathlib import Path

import acg_certificate_figure as budgets
import acg_results_figures as gfx
import acg_segments_figure as segments
from acg_report_io import OUT, require
from matplotlib.patches import Rectangle


def location(grid, n):
    """For each mask count the pairs for which both openings can finish."""
    require(len(grid) == n, "incomplete four-block grid")
    result = {}
    for mask in segments.study.SIX:
        marks = [d[mask] for _, d in grid]
        require(all(score in range(3) for score in marks), "unknown joint outcome")
        result[mask] = sum(v > 0 for v in marks)
    return result


def diagram():
    nine = location(segments.data(), 54)
    fresh = location(segments.data(OUT / "fast", expected_n=69, tracks=segments.FRESH), 69)
    right = budgets.series(percentages=False)["R0"]
    width, height = gfx.WIDTH * 72, 125
    fig = gfx.plt.figure(figsize=(gfx.WIDTH, height / 72))
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, width), ylim=(height, 0))
    ax.axis("off")
    teal, pale, ink = "#105d68", "#d4dee1", gfx.INK

    def text(x, y, label, size=7.45, align="center", bold=False, color=ink):
        ax.text(x, y, str(label), ha=align, va="center", color=color, size=size, weight="bold" if bold else "normal")

    def square(x, y, w, h, color):
        ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, linewidth=0, facecolor=color))

    text(0, 6, "(a) Four blocks of 2 s", size=8, align="left", bold=True)
    text(1, 20, "Shared", align="left")
    text(76, 20, "Nine (54)", bold=True)
    text(132, 20, "Fresh (69)", bold=True)
    for i, mask in enumerate(segments.study.SIX):
        y = 35 + 14.7 * i + (6 if i >= 3 else 0)
        for j, number in enumerate("1234"):
            x = 6.1 + j * 11.6
            square(x, y, 10.7, 12.2, ink if number in mask else "#e8eef1")
            if number in mask:
                text(x, y, number, color="white")
        for start, count, n in ((67, nine[mask], 54), (123, fresh[mask], 69)):
            text(start - 8, y, count, bold=True)
            for value, col in ((n, "#e8eef1"), (count, teal)):
                ax.add_patch(Rectangle((start, y - 3.3), value * 34 / n, 6.6, color=col, linewidth=0))
    ax.plot([166.5] * 2, [1, 121], lw=0.55, color=pale)

    text(174, 6, "(b) Two blocks of 4 s · Fresh (69)", size=8, align="left", bold=True)
    # Ranges across 128 fixed depth-first orders. Each policy gets the same
    # allowance on every pair, including work spent on failures.
    require(right["x"][-2] <= 75, "work axis would crop a breakpoint")
    x = right["x"]
    lower, upper = right["Last"][0], right["First"][2]
    require(all(a >= b for a, b in zip(lower, upper, strict=True)), "fixed order reversal")
    chart = fig.add_axes([188 / width, 30 / height, 153 / width, 77 / height])
    chart.set(xlim=(0, 75), ylim=(0, 34), xticks=[0, 15, 30, 45, 60, 75], yticks=[0, 10, 20, 30])
    chart.spines["left"].set_visible(False)
    chart.spines["bottom"].set_color(gfx.MID)
    chart.tick_params(axis="y", length=0)
    chart.grid(axis="y", color=pale, lw=0.42)
    for side, edge, fill, ls in (("Last", teal, "#b4d9dc", "-"), ("First", "#813900", "#f4d5b4", "--")):
        lo, _, hi = right[side]
        chart.fill_between(x, lo, hi, step="post", color=fill, lw=0)
        for y in (lo, hi):
            chart.step(x, y, where="post", color=edge, lw=0.94, ls=ls)
    chart.text(48, 32.8, "Last  31", ha="center", va="center", size=7.5, weight="bold", color=teal)
    chart.text(55, 10.5, "First  7", ha="center", va="center", size=7.5, weight="bold", color="#813900")
    require(lower[-1] == 31 and upper[-1] == 7, "changed endpoint label")
    text(265, 119, "Step limit per pair (millions)")
    return fig


def render(write=False, preview=None):
    gfx.PLOTS["agreement"] = diagram
    gfx.render("agreement", write, preview)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--preview", type=Path)
    args = parser.parse_args()
    render(args.write, args.preview)
