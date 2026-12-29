"""Two Nine cases where the equally sized searches disagree, from the closed grid."""

import argparse
import csv
from itertools import product
from pathlib import Path

import acg_results_figures as gfx
from acg_report_io import OUT, require
from matplotlib.patches import Rectangle

WORDS = tuple(a + b for a, b in product("AB", repeat=2))
SAMPLES = (("desert-2", "5"), ("winter-4", "7"))


def cases(folder=OUT / "layouts"):
    cells = {p: {} for p in SAMPLES}
    with (folder / "segments-cells.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            p = (r["track"], r["replicate"])
            if p not in cells:
                continue
            key = r["opening"], r["window"]
            require(key not in cells[p], "duplicate cell")
            passed = r["terminal"] == "finish"
            require(bool(r["finish_ms"]) == passed, "ambiguous finish")
            cells[p][key] = passed
    results = {}
    expected = {(arm, x + y) for arm in "AB" for x in WORDS for y in WORDS}
    for p, block in cells.items():
        require(set(block) == expected, "incomplete example")
        for j in (0, 1):
            valid = [y for y in WORDS if all(any(x[j] == arm and block[arm, x + y] for x in WORDS) for arm in "AB")]
            results[p, j] = " ".join(valid)
    with (folder / "keep-menus.csv").open(encoding="utf-8", newline="") as f:
        recorded = {}
        for r in csv.DictReader(f):
            p = (r["track"], r["replicate"])
            if p not in cells or r["method"] not in ("keep1", "keep2"):
                continue
            key = p, int(r["method"][-1]) - 1
            require(key not in recorded, "duplicate menu")
            recorded[key] = r["endings"]
    require(results == recorded, "recorded endings do not match the successful cells")
    require([results[p, j] for p in SAMPLES for j in (0, 1)] == ["AA", "", "", "BB"], "example changed")
    return cells, results


def diagram():
    cells, endings = cases()
    width, height = 464, 193
    fig = gfx.plt.figure(figsize=(width / 72, height / 72))
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, width), ylim=(height, 0))
    ax.axis("off")
    teal, pale, ink = "#105d68", "#eff2f4", gfx.INK

    def text(x, y, s, *, bold=False, color=ink, size=8.4, align="center"):
        ax.text(x, y, s, ha=align, va="center", fontsize=size, color=color, weight="bold" if bold else "normal")

    def rule(x1, x2, y):
        ax.plot([x1, x2], [y, y], color=gfx.PALE, lw=0.55, solid_capstyle="butt")

    for ix, p in enumerate(SAMPLES):
        x = ix * 239
        name, track = p[0].split("-")
        text(x + 1, 6, f"({chr(97 + ix)}) {name.title()} {track}, replicate {p[1]}", bold=True, size=9, align="left")
        text(x + 162, 21, "Ending", size=8.2, bold=True)
        rule(x + 101, x + 223, 27)
        for c, name in enumerate(("Car", "Start", "Keep")):
            text(x + (10, 44, 79)[c], 35, name)
        for c, word in enumerate(WORDS):
            text(x + 115.5 + 31 * c, 35, word)
        for a, arm in enumerate("AB"):
            y = 49 + 60 * a
            rule(x, x + 223, y - 7.5)
            text(x + 10, y + 21, arm, bold=True, size=10)
            for i, start in enumerate(WORDS):
                v = y + 14 * i
                join = "+".join(str(j + 1) for j in range(2) if start[j] == arm)
                text(x + 44, v, start)
                text(x + 79, v, join or "–")
                for j, end in enumerate(WORDS):
                    cx = x + 115.5 + 31 * j
                    success = cells[p][arm, start + end]
                    ax.add_patch(Rectangle((cx - 14.5, v - 6.3), 29, 12.6, lw=0, facecolor=teal if success else pale))
                    if success:
                        ax.plot(cx, v, marker="o", ms=4.1, mec="none", mfc="white")
        rule(x, x + 223, 159.5)
        for j in (0, 1):
            x0 = x + 112 * j
            text(x0 + 1, 170, f"Keep {j + 1}", bold=True, align="left")
            value = endings[p, j]
            text(x0 + 43, 170, value or "None", bold=bool(value), color=teal if value else ink, align="left")
        text(x + 1, 186, "Common endings that permit two finishes", size=8.1, align="left")
    ax.plot([231] * 2, [1, 190], lw=0.55, color=gfx.PALE)
    return fig


def render(write=False, preview=None):
    gfx.PLOTS["keep"] = diagram
    gfx.render("keep", write, preview)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--preview", type=Path)
    opts = cli.parse_args()
    render(opts.write, opts.preview)
