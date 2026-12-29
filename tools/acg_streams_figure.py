"""Show how the sign of a sharing advantage changes across rounds on each pair."""

import argparse
import csv
from itertools import groupby
from pathlib import Path

import acg_results_figures as gfx
from acg_report_io import OUT, label, read, require
from matplotlib.patches import Rectangle

DATA = OUT / "fast"
FIXED = ("last", "fast", "probe")
NAMES = ("Round 0", "Round 1", "Round 2", "Round 3", "Fixed Last", "Fast", "Probe")
TRACKS = ("D1", "D2", "D4", "D5", "S1", "S2", "S3", "S5", "S6", "W2", "W4", "W5")


def collect(cases, witnesses, summary):
    scores = {}
    for row in cases:
        p = label(row["track"]), int(row["replicate"])
        k = int(row["round"])
        diff = int(row["last"]) - int(row["first"])
        slots = scores.setdefault(p, {})
        require(0 <= k < 4 and k not in slots and abs(diff) <= 1, "invalid round or difference")
        slots[k] = diff
    for row in witnesses:
        if row["rounds"] != "full" or row["fixed"] not in FIXED:
            continue
        p = label(row["track"]), int(row["replicate"])
        k = 4 + FIXED.index(row["fixed"])
        require(p in scores and k not in scores[p] and row["reply_constraint"] == "first", "fixed choice")
        scores[p][k] = int(row["margin"])
    pairs = sorted(scores)
    require(len(pairs) == 69 and tuple(sorted({t for t, _ in pairs})) == TRACKS, "pair coverage")
    for (_, index), margins in scores.items():
        require(0 <= index <= 7 and set(margins) == set(range(7)), "missing observation")
        require(-2 <= margins[4] <= min(margins[k] for k in range(4)), "fixed choice exceeds adaptive")
        require(all(-2 <= margins[i] <= margins[4] for i in (5, 6)), "frozen decision exceeds fixed")
    totals = [sum(row[k] for row in scores.values()) for k in range(len(NAMES))]
    expected = [r["last"] - r["first"] for r in summary["rounds"]]
    expected += [summary["margins"]["full"][key]["total"] for key in FIXED]
    require(totals == expected, "figure totals")
    return [(p, tuple(scores[p][i] for i in range(len(NAMES)))) for p in pairs]


def grid():
    def rows(name):
        with (DATA / f"streams-{name}.csv").open(newline="", encoding="utf-8") as file:
            return list(csv.DictReader(file))

    return collect(rows("cases"), rows("witnesses"), read(DATA / "streams-summary.json")["results"])


def diagram(records=None):
    """Every positive cell means one more finish with a common last block than the First maximum."""
    if records is None:
        records = grid()
    split = [[e for e in records if e[0][0] in group] for group in (TRACKS[:6], TRACKS[6:])]
    width, height = 465, 302
    fig = gfx.plt.figure(figsize=(width / 72, height / 72))
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, width), ylim=(height, 0))
    ax.axis("off")

    def mark(x, y, s, size=8.2, alignment="center", bold=False, colour=gfx.INK):
        ax.text(x, y, s, ha=alignment, va="center", color=colour, size=size, weight="bold" if bold else "normal")

    def sample(x, y, k):
        # Labels keep both sign and magnitude visible in monochrome.
        fill = {1: "#175668", 0: "#e6edf0", -1: "#fadabc", -2: "#8d3a08"}[k]
        ax.add_patch(Rectangle((x - 4.9, y - 5.8), 9.8, 11.6, linewidth=0, facecolor=fill))
        if k:
            mark(
                x,
                y,
                {1: "+", -1: "−", -2: "−2"}[k],
                6.1 if k == -2 else 9.2,
                bold=k != -2,
                colour="white" if k in (1, -2) else "#772f08",
            )

    for h, subset in enumerate(split):
        y = 6 + 143 * h
        mark(0, y, "Track", alignment="left", bold=True)
        mark(0, y + 13, "Pair", alignment="left")
        x = 55
        for track, group in groupby(subset, key=lambda col: col[0][0]):
            cols = list(group)
            mark(x + 5.5 * (len(cols) - 1), y, track, bold=True)
            ax.plot((x - 4.9, x + 11 * (len(cols) - 1) + 4.9), [y + 6] * 2, color=gfx.MID, lw=0.5)
            for (_, idx), values in cols:
                mark(x, y + 13, str(idx), 7.5)
                for i, margin in enumerate(values):
                    sample(x, y + 27 + 13 * i + (6 if i >= 4 else 0), margin)
                x += 11
            x += 3
        require(x - 9 <= width, "grid too wide")
        ax.plot([0, x - 9], [y + 75.5] * 2, color=gfx.MID, lw=0.4)
        for k, title in enumerate(NAMES):
            mark(0, y + 27 + 13 * k + (6 if k >= 4 else 0), title, alignment="left")
    for x, k, title in (
        (6, 1, "One more finish"),
        (128, 0, "Equal count"),
        (231, -1, "One fewer finish"),
        (357, -2, "Two fewer finishes"),
    ):
        sample(x, 293, k)
        mark(x + 10, 293, title, alignment="left")
    return fig


def render(write=False, preview=None):
    gfx.PLOTS["streams"] = diagram
    gfx.render("streams", write, preview)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--preview", type=Path)
    args = parser.parse_args()
    render(args.write, args.preview)
