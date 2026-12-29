"""Chart the full cost profiles for two verified finishes, with no choice of a single cutoff."""

import argparse
import csv
import math
from fractions import Fraction
from pathlib import Path

import acg_results_figures as gfx
from acg_report_io import OUT, read, require

DATA = OUT / "layouts"
INK = gfx.INK
MID = "#4a6979"


def groups(complete):
    data = read(DATA / "sharing-work.json")["panels"]
    with (DATA / "sharing-work-caps.csv").open(newline="") as f:
        records = list(csv.DictReader(f))
    names = ("Five", "Nine", "Fastest") if complete else ("Five", "Nine")
    require(set(data) == set(names) == {r["panel"] for r in records}, "incomplete cap data")
    result = []
    for name in names:
        n = data[name]["pairs"]
        free = data[name]["unrestricted"]["free"]
        require(0 < free <= n, "no unrestricted pairs for the relative profile")
        item = {"name": name, "n": n, "free": free}
        for scale in ("steps", "multiple"):
            denominator = n if scale == "steps" else free
            entries = [r for r in records if r["panel"] == name and r["scale"] == scale]
            x = [Fraction(r["start"]) for r in entries]
            require(x[0] == 0 and x == sorted(set(x)) and entries[-1]["end"] == "", "steps not ordered")
            if scale == "multiple":
                # A zero percent premium means the cost of the cheapest unrestricted pair of successes.
                # Pairs without two Free successes have no defined work ratio.
                require(len(x) > 1 and x[1] == 1, "missing unrestricted assignment")
                entries, x = entries[1:], [100 * (v - 1) for v in x[1:]]
            else:
                x = [v / 1_000_000 for v in x]
            ys = {}
            for mode in ("first", "last"):
                y = [int(r[mode]) for r in entries]
                require(y == sorted(y) and y[-1] == data[name]["unrestricted"][mode] <= denominator, "wrong plateau")
                ys[mode] = [v * 100 / denominator for v in y]
            item[scale] = ([float(v) for v in x], ys)
        result.append(item)
    return result


def frame(sets):
    columns = len(sets)
    fig = gfx.plt.figure(figsize=(6.2, 3.76))
    dx = 0.899 / columns
    for j, scale in enumerate(("steps", "multiple")):
        peak = max(r[scale][0][-1] for r in sets)
        end = max(45, 15 * math.ceil(peak / 15)) if j == 0 else max(1, math.ceil(peak))
        for i, item in enumerate(sets):
            ax = fig.add_axes([0.101 + i * dx, 0.596 - j * 0.461, dx - 0.035, 0.276])
            if not j:
                ax.set_title(f"{item['name']}   ({item['n']} pairs)", pad=6, fontsize=8.5)
            else:
                ax.set_title(f"{item['free']} feasible pairs", pad=3.2, fontsize=8.1)
            ax.set(xlim=(0, end), ylim=(-2, 102))
            ax.set_yticks([0, 25, 50, 75, 100])
            if i:
                ax.set_yticklabels([])
            else:
                ax.set_ylabel("Both finish (%)", fontsize=8.1)
            ax.grid(axis="y")
            ax.spines["left"].set_visible(False)
            ax.tick_params(axis="y", length=0, labelsize=7.6)
            ticks = [0, end // 3, 2 * end // 3, end] if j == 0 else [0, end / 2, end]
            ax.set_xticks(ticks, labels=[f"{v:g}" for v in ticks], fontsize=7.6)
            x, ys = item[scale]
            for key, color, style in (("last", INK, "-"), ("first", MID, (0, (3, 1.5)))):
                y = ys[key]
                ax.step(
                    [*x, end],
                    [*y, y[-1]],
                    where="post",
                    color=color,
                    lw=1.45,
                    linestyle=style,
                    solid_capstyle="butt",
                    label=key.title(),
                )
                if j:
                    ax.plot(0, y[0], "o", ms=3, mfc=color, mew=0, clip_on=False)
            if not i and not j:
                fig.legend(
                    *ax.get_legend_handles_labels(),
                    ncol=2,
                    fontsize=8.6,
                    loc="upper center",
                    bbox_to_anchor=(0.536, 0.981),
                    handlelength=2.25,
                )
    for y, caption in (
        (0.501, "Common cap per pair (million simulator steps)"),
        (0.024, "Extra work allowed above each pair’s minimum without sharing (%)"),
    ):
        fig.text(0.534, y, caption, ha="center", va="bottom", fontsize=8.5)
    return fig


def render(write=False, preview=None, complete=True):
    data = groups(complete)
    gfx.PLOTS["sharing-work"] = lambda: frame(data)
    gfx.render("sharing-work", write, preview)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--preview", type=Path)
    p.add_argument("--earlier", action="store_true")
    args = p.parse_args()
    render(args.write, args.preview, not args.earlier)
