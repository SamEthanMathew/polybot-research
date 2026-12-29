"""Plot the 3 s and 8 s own-minus-borrowed gaps for every guide on each additional layout."""

import argparse
from pathlib import Path

import acg_results_figures as figures
from acg_layout_audit import GUIDES, TRACKS
from acg_report_io import OUT, read, require

INK, MID = figures.INK, figures.MID
TITLE = {"source": "Starting lap", "standard": "Standard", "once": "Once"}


def plot_rows(summary):
    rows = []
    require(set(summary["by_track"]) == set(TRACKS), "panel coverage")
    for t in (*TRACKS, None):
        data = summary["by_track"][t] if t else summary["overall"]
        n = data["receivers"]
        require(n == 2 * (summary["flow_by_track"][t] if t else summary["flow"])["eligible"], "receiver count")
        changes = {}
        for guide in GUIDES:
            block = data["gaps"][guide]
            values = []
            for h in ("3000", "8000"):
                row = block[h]
                require(row["n"] == n, "wrong panel denominator")
                diff = None
                if n:
                    paired = row["paired"]
                    require(sum(paired.values()) == n, "wrong paired denominator")
                    diff = 100 * (paired["first_only"] - paired["second_only"]) / n
                require(diff == row["difference_pp"], "guide gap inconsistent with matched counts")
                values.append(diff)
            require((values[1] - values[0] if n else None) == block["change_pp"], "wrong gap change")
            changes[guide] = values
        rows.append((t.replace("-", " ").title() if t else "Pooled", n, changes))
    for g in GUIDES:
        for h in (0, 1):
            total = sum(n * d[g][h] for _, n, d in rows[:-1] if n)
            _, n, d = rows[-1]
            if n:
                require(abs(total / n - d[g][h]) < 1e-10, "pooled gap inconsistent with track gaps")
    return rows


def frame(rows):
    fig = figures.plt.figure(figsize=(6.04, 2.64))
    # Open circle and smaller filled centre also show identical values without moving either point.
    y = len(rows) - 1
    for i, g in enumerate(GUIDES):
        ax = fig.add_axes([0.201 + i * 0.275, 0.185, 0.242, 0.683])
        ax.set_title(TITLE[g], fontsize=8.6, pad=5)
        ax.set(xlim=(-110, 110), ylim=(-0.52, y + 0.5), xticks=(-100, -50, 0, 50, 100), yticks=[])
        ax.spines["left"].set_visible(False)
        ax.grid(axis="x")
        ax.axvline(0, linewidth=0.8, color="#879aa4")
        for j, (name, n, a) in enumerate(rows):
            k = y - j
            if i == 0:
                style = {"weight": "bold" if k == 0 else "normal", "va": "center", "fontsize": 8.0}
                ax.text(-286, k, name, ha="left", **style)
                ax.text(-136, k, str(n), ha="right", **style)
            if not n:
                ax.text(
                    0,
                    k,
                    "No pair",
                    ha="center",
                    va="center",
                    color=MID,
                    bbox=dict(boxstyle="square,pad=.05", facecolor="white", edgecolor="none"),
                )
                continue
            lo, hi = a[g]
            ax.plot([lo, hi], [k, k], color=MID, solid_capstyle="butt", lw=1.1, zorder=2.5)
            ax.plot(lo, k, "o", markersize=6.2, markeredgewidth=1.05, color=INK, mfc="white", zorder=3)
            ax.plot(hi, k, "o", markersize=3.4, markeredgewidth=0, color=INK, zorder=4)
        if not i:
            ax.text(-286, y + 0.88, "Track", ha="left", weight="bold", fontsize=8.3)
            ax.text(-136, y + 0.88, "N", ha="right", weight="bold", fontsize=8.3)
        if i == 1:
            ax.set_xlabel("Own minus borrowed finishes (percentage points)", fontsize=8.1, labelpad=4)
    fig.add_artist(
        figures.mpl.lines.Line2D([0.010, 0.993], [0.2533, 0.2533], transform=fig.transFigure, color=MID, linewidth=0.55)
    )
    return fig


def render(write=False, preview=None):
    rows = plot_rows(read(OUT / "layouts/summary.json"))
    figures.PLOTS["guide-gaps"] = lambda: frame(rows)
    figures.render("guide-gaps", write, preview)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--preview", type=Path)
    args = p.parse_args()
    render(args.write, args.preview)
