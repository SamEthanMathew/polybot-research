"""Show receiver outcomes and finish rates under the two mixed orders."""

import argparse
import csv
from collections import Counter
from pathlib import Path

import acg_results_figures as figures
from acg_report_io import OUT, name, read, require

INK, MID = figures.INK, figures.MID
CELLS = ("both", "BO_only", "OB_only", "neither")


def group_rows(table, summary, new):
    """Derive all mixed results from the receiver table, then check the panel summary."""
    with table.open(newline="") as handle:
        records = list(csv.DictReader(handle))
    require(len(records) == (108 if new else 244), "panel size")
    tracks = summary["by_track"]
    require(len(tracks) == (9 if new else 5) and set(tracks) == {v["track"] for v in records}, "track list")
    rows = []
    for track in [*sorted(tracks), None]:
        group = [v for v in records if track is None or v["track"] == track]
        c = Counter(int(v["outcomes"][1:3], 2) for v in group)
        four = (c[3], c[1], c[2], c[0])
        d = tracks[track] if track else (summary if new else summary["overall"])
        paired = d["same_prefix"] if new else d["paired"]
        require(sum(four) == len(group) > 0 and four == tuple(paired[k] for k in CELLS), "mixed completion mismatch")
        text = name(track) if track else ("Nine tracks" if new else "Five tracks")
        rows.append((text, len(group), *four))
    return rows


def frame(panels):
    fig = figures.plt.figure(figsize=(6.08, 3.68))
    ax = fig.add_axes([0.565, 0.116, 0.42, 0.752])
    top = sum(len(x) for x in panels) - 1 + 0.65 * (len(panels) - 1)
    ax.set(xlim=(-3, 103), ylim=(-0.65, top + 0.7), xticks=[0, 25, 50, 75, 100], yticks=[])
    ax.spines["left"].set_visible(False)
    ax.grid(axis="x")
    ax.set_xlabel("Finished (% of all receivers on the row)", fontsize=8.0)
    x = [-144, -100, -82, -62, -40, -15]

    def text(col, y, s, bold, head=False):
        ax.text(
            x[col],
            y,
            str(s),
            va="center",
            ha="right" if col else "left",
            fontsize=7.8 if head else 7.7,
            weight="bold" if bold else "normal",
            color=INK,
        )

    for j, s in enumerate(["Tracks", "N", "Both", "Early", "Late", "Neither"]):
        text(j, top + 1.25, s, True, True)
    for pos, lab, open_dot in ((1, "Borrow early", True), (57, "Borrow late", False)):
        ax.plot(
            pos,
            top + 1.25,
            "o",
            mfc="white" if open_dot else INK,
            mec=INK,
            ms=5.9 if open_dot else 3.2,
            mew=1 if open_dot else 0,
            clip_on=False,
        )
        ax.text(pos + 4, top + 1.25, lab, va="center", ha="left", fontsize=7.9, weight="bold")
    y = top
    for panel in panels:
        for i, row in enumerate(panel):
            _, n, both, early, late, _ = row
            total = i == len(panel) - 1
            if total:
                ax.fill_between([-145, 103], y - 0.5, y + 0.5, color="#e8eff2", clip_on=False, zorder=-1, lw=0)
            for j, s in enumerate(row):
                text(j, y, s, total)
            a, b = 100 * (both + early) / n, 100 * (both + late) / n
            ax.plot([a, b], [y, y], solid_capstyle="butt", lw=1.25, color=MID, zorder=2)
            ax.plot(a, y, "o", markersize=5.9, mec=INK, mfc="white", mew=1.0, zorder=3)
            ax.plot(b, y, "o", markersize=3.1, mfc=INK, mew=0, zorder=4)
            y -= 1
        y -= 0.65
    return fig


def compact(panels):
    fig = figures.plt.figure(figsize=(figures.WIDTH, 2.01))
    for side, rows in enumerate(panels):
        ax = fig.add_axes([0.123 + 0.51 * side, 0.148, 0.35, 0.069 * len(rows)])
        ax.set(xlim=(-4, 104), ylim=(-0.56, len(rows) - 0.47), xticks=(0, 25, 50, 75, 100), yticks=[])
        ax.spines["left"].set_visible(False)
        ax.grid(axis="x")
        ax.set_title(
            ("Original tracks" if not side else "Further tracks") + " (% finished)", loc="center", fontsize=8.0, pad=3
        )
        for i, (track, n, both, early, late, _) in enumerate(rows):
            y = len(rows) - i - 1
            s = "All" if y == 0 else track[0] + track.split()[-1]
            if y == 0:
                ax.fill_between([-40, 104], -0.48, 0.48, color="#e8eff2", clip_on=False, zorder=-1, lw=0)
            ax.text(-6, y, f"{s} ({n})", va="center", ha="right", weight="bold" if not y else "normal", fontsize=7.1)
            a, b = 100 * (both + early) / n, 100 * (both + late) / n
            ax.plot([a, b], [y, y], solid_capstyle="butt", lw=1.05, color=MID, zorder=2)
            ax.plot(a, y, "o", markersize=5.45, mec=INK, mfc="white", mew=0.95, zorder=3)
            ax.plot(b, y, "o", markersize=2.9, mfc=INK, mew=0, zorder=4)

    key = fig.add_axes([0.012, 0.683, 0.456, 0.31])
    key.set(xlim=(0, 1), ylim=(0, 1))
    key.axis("off")
    for x, t in ((0.496, "First 4 s"), (0.832, "Last 4 s")):
        key.text(x, 0.855, t, ha="center", va="center", fontsize=7.4, weight="bold")
    for j, (lbl, a, b) in enumerate((("Early", "Borrow", "Own"), ("Late", "Own", "Borrow"))):
        y = 0.573 - j * 0.315
        key.plot(
            0.038,
            y,
            "o",
            markersize=(5.45 if j == 0 else 2.9),
            mew=0.95 if j == 0 else 0,
            mfc="white" if j == 0 else INK,
            mec=INK,
        )
        key.text(0.092, y, lbl, ha="left", va="center")
        for x, s in ((0.496, a), (0.832, b)):
            fg, bg = ("white", INK) if s == "Borrow" else (INK, figures.PALE)
            key.fill_between([x - 0.157, x + 0.157], y - 0.131, y + 0.131, color=bg, lw=0)
            key.text(x, y, s, color=fg, va="center", ha="center", fontsize=7.15)
    return fig


def main_data():
    import acg_blocks_audit as audit

    values = {tuple(e["job"]): e["row"] for e in read(OUT / "layouts/blocks/results.json")["jobs"]}
    require(len(values) == 216, "mixed schedule")
    keys = [k[:3] for k in values if k[-1] == "OB"]
    require(len(keys) == 108, "mixed receiver count")
    new = []
    for track in [*sorted({k[0] for k in keys}), None]:
        group = [k for k in keys if not track or k[0] == track]
        d = audit.paired(values, group)
        new.append((name(track) if track else "Nine tracks", len(group), *[d[k] for k in CELLS]))
    return [group_rows(OUT / "placement/receivers.csv", read(OUT / "placement/summary.json"), False), new]


def article(write=False, preview=None):
    rows = main_data()
    figures.PLOTS["placement"] = lambda: compact(rows)
    figures.render("placement", write, preview)


def render(write=False, preview=None):
    panels = [
        group_rows(OUT / "placement/receivers.csv", read(OUT / "placement/summary.json"), False),
        group_rows(OUT / "layouts/block-cases.csv", read(OUT / "layouts/blocks/summary.json"), True),
    ]
    require(panels == main_data(), "article and companion placements differ")
    article(write, preview)
    figures.PLOTS["blocks"] = lambda: frame(panels)
    figures.render("blocks", write, preview)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--preview", type=Path)
    a = p.parse_args()
    render(a.write, a.preview)
