"""Which pairs can finish under each of the 16 ways to require agreement?"""

import argparse
import csv
from itertools import groupby
from pathlib import Path

import acg_results_figures as gfx
import acg_segments_results as study
from acg_report_io import label, read, require
from matplotlib.patches import Rectangle

TRACKS = ("D2", "D4", "D5", "S1", "S2", "S3", "S6", "W2", "W4")
FRESH = ("D1", "D2", "D4", "D5", "S1", "S2", "S3", "S5", "S6", "W2", "W4", "W5")


def collect(rows, summary, *, expected_n=54, tracks=TRACKS):
    cells = {}
    for row in rows:
        name = label(row["track"])
        p = name, int(row["replicate"])
        s = "" if row["share"] == "None" else row["share"]
        best, fast = int(row["best"]), int(row["fast"])
        block = cells.setdefault(p, {})
        require(s in study.SHARED and s not in block and 0 <= fast <= best <= 2, "bad case entry")
        require((fast == 2) == bool(int(row["fast_both"])), "changed pre-search success")
        require((best == 2) == bool(int(row["two"])), "changed joint optimum")
        block[s] = int(best == 2) + int(fast == 2)
    require(len(cells) == expected_n and tuple(sorted({t for t, _ in cells})) == tracks, "missing track")
    require(tuple(sorted(label(t) for t in summary["tracks"])) == tracks, "missing track summary")
    for (_, i), m in cells.items():
        require(0 <= i < 8 and tuple(m) == study.SHARED, "invalid pair columns")
        for a in study.SHARED:
            for b in study.SHARED:
                if set(a) < set(b):
                    require(m[a] or not m[b], "a stronger restriction alone cannot enable success")
    for s in study.SHARED:
        values = [m[s] for m in cells.values()]
        expected = summary["masks"][s]
        require(sum(bool(v) for v in values) == expected["joint"], "wrong best total")
        require(values.count(2) == expected["fast_both"], "wrong fast total")
        for track, counts in summary["tracks"].items():
            group = [m[s] for (t, _), m in cells.items() if t == label(track)]
            require(len(group) == counts[s]["n"] and group.count(0) == len(group) - counts[s]["joint"], "track totals")
    return sorted(cells.items())


def data(folder=study.DATA, **kwargs):
    with (folder / "segments-choices.csv").open(newline="", encoding="utf-8") as f:
        return collect(csv.DictReader(f), read(folder / "segments-summary.json"), **kwargs)


def diagram(records=None):
    if records is None:
        records = data()
    width, height = 466, 293
    fig = gfx.plt.figure(figsize=(width / 72, height / 72))
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, width), ylim=(height, 0))
    ax.axis("off")

    def title(x, y, s, size=8, align="center", bold=False, colour=gfx.INK):
        ax.text(x, y, s, ha=align, va="center", color=colour, size=size, weight="bold" if bold else "normal")

    def square(x, y, w, h, colour):
        ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, linewidth=0, facecolor=colour))

    def result(x, y, n):
        square(x, y, 5.4, 11, ("#eff2f4", "#bfd5df", "#175668")[n])
        if n == 1:
            ax.plot(x, y, "o", ms=2.8, mew=0, color="#18475a")
        elif n == 2:
            ax.plot(x, y, "+", ms=4.2, mew=0.9, color="white")

    def band(j, s):
        return 34 + 13 * j + len(s) * 6

    title(20, 6, "Shared", bold=True)
    for i, s in enumerate(study.SLOTS):
        title(5 + i * 10, 19, s, 7.5)
    title(421, 6, "Both cars", align="left", bold=True)
    title(425, 19, "Best", 7.5)
    title(453, 19, "Fast", 7.5)
    x = 50
    for track, group in groupby(records, key=lambda pair: pair[0][0]):
        items = list(group)
        end = x + 6 * (len(items) - 1)
        title((x + end) / 2, 6, track, 7.6, bold=True)
        ax.plot([x - 2.6, end + 2.6], [12, 12], color=gfx.MID, lw=0.6)
        for (_, i), numbers in items:
            title(x, 19, str(i), 6.65)
            for j, s in enumerate(study.SHARED):
                result(x, band(j, s), numbers[s])
            x += 6
        x += 4
    require(x < 414, "track grid too wide")

    for j, s in enumerate(study.SHARED):
        y = band(j, s)
        if not s:
            title(20, y, "None", 8)
        for i, slot in enumerate(study.SLOTS if s else ""):
            selected = slot in s
            square(5 + i * 10, y, 9, 10, "#943c05" if selected else "#eff2f4")
            if selected:
                title(5 + i * 10, y, slot, 7.1, colour="white", bold=True)
        scores = [m[s] for p, m in records]
        title(425, y, str(len(scores) - scores.count(0)), 8.4, bold=True)
        title(453, y, str(scores.count(2)), 8.4)
        if j and len(s) != len(study.SHARED[j - 1]):
            ax.plot([0, 466], [y - 9.5, y - 9.5], lw=0.46, color=gfx.PALE)
    for x, n, s in [(5, 2, "Fast finishes both"), (158, 1, "Possible, Fast misses"), (330, 0, "No joint success")]:
        result(x, 282, n)
        title(x + 8, 282, s, 8.5, align="left")
    return fig


def render(write=False, preview=None):
    gfx.PLOTS["segments"] = diagram
    gfx.render("segments", write, preview)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--preview", type=Path)
    args = parser.parse_args()
    render(args.write, args.preview)
