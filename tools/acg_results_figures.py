"""Generate ACG plots directly from reduced measurements, with no simulation or network.

Requires Matplotlib and NumPy only. The separate numerical checks use the standard library.
Use --preview DIRECTORY for larger PNG renderings and --write for the manuscript PDFs.
"""

import argparse
import csv
import io
from collections import defaultdict
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import acg_checkpoint_groups as checkpoints
import acg_label_resampling as resample
import acg_pair_outcomes as pairs
import acg_playback_transitions as transitions
import matplotlib.pyplot as plt
import numpy as np
from acg_report_io import DOC, HISTORY, OUT, label, read, require, sha
from matplotlib.ticker import NullLocator

WIDTH = 12.2 / 2.54
FIGURES = DOC / "manuscript/figures"
INK, MID, PALE = "#132b3c", "#4d7082", "#b2c4cc"
STYLE = {
    "font.family": "DejaVu Sans",
    "font.size": 7.45,
    "text.color": INK,
    "axes.labelcolor": INK,
    "axes.edgecolor": INK,
    "xtick.color": INK,
    "ytick.color": INK,
    "axes.titlesize": 8.1,
    "axes.titleweight": "bold",
    "axes.titlepad": 5,
    "axes.labelpad": 3,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.linewidth": 0.55,
    "axes.axisbelow": True,
    "axes.unicode_minus": True,
    "grid.color": "#d0d6db",
    "grid.linewidth": 0.46,
    "xtick.major.width": 0.55,
    "ytick.major.width": 0.55,
    "xtick.major.size": 2.6,
    "ytick.major.size": 2.6,
    "xtick.major.pad": 2.5,
    "ytick.major.pad": 2.5,
    "legend.frameon": False,
    "legend.borderaxespad": 0,
    "legend.borderpad": 0,
    "legend.handletextpad": 0.35,
    "legend.handlelength": 1.0,
    "legend.columnspacing": 1.0,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "pdf.compression": 9,
}
PINS = {
    "paired_separation.csv": "02e1444f9597ed800b653d9b14f8ecd6c31fdb7c1b0c96c4c84bbc2a8ff6e2e4",
    "late_cases.csv": "818d1e49f85f9242dea179d2033f1eb897d96ec4518cea0814a1314c34fa8648",
    "release_summary.json": "3d2d9a02adad86d09146bfdb12c1d2544aa18392d456c679305c30e4c55bf4ee",
}


def csv_data(name):
    path = HISTORY / name
    require(sha(path) == PINS[name], f"changed data for {name}")
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def bottom_only(axis):
    axis.tick_params(axis="y", length=0, pad=3)
    axis.spines.left.set_visible(False)
    axis.grid(axis="x")


def crossing():
    moments = (0, 1, 3, 5, 8)
    observations = csv_data("paired_separation.csv")
    openings = [r for r in csv_data("late_cases.csv") if r["stage"] == "opening"]
    require(len(openings) == 244 and len(observations) == 1220, "missing opening exchanges")
    fig = plt.figure(figsize=(WIDTH, 1.90))
    a = fig.add_axes([0.003, 0.09, 0.446, 0.715])
    b = fig.add_axes([0.574, 0.238, 0.416, 0.567])
    a.set(xlim=(0, 1), ylim=(0, 1))
    a.set(xticks=[], yticks=[])
    a.axis("off")
    a.set_title("(a) Whole continuations", loc="left", pad=8)
    b.set_title("(b) Separation (m, log scale)", loc="left", pad=8)
    a.text(0.123, 0.86, "Opening", ha="center")
    a.text(0.427, 0.86, "Rest", ha="center")
    a.text(0.965, 0.86, "Finished", ha="right")
    a.plot([0.24, 0.24], [0.07, 0.8], color=MID, lw=0.6)
    a.text(0.24, 0.018, "Split b", ha="center", va="top")

    def segment(x0, x1, y, i):
        fg, bg = ("white", INK) if i == 0 else (INK, PALE)
        a.fill_between([x0, x1], y - 0.070, y + 0.070, color=bg, linewidth=0)
        a.text((x0 + x1) / 2, y, "AB"[i], color=fg, ha="center", va="center", weight="bold")

    for pos, (i, j) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
        y = 0.69 - 0.17 * pos
        segment(0.017, 0.224, y, i)
        segment(0.256, 0.607, y, j)
        rs = [r for r in openings if r["receiver"] == transitions.RECEIVERS[i]]
        require(len(rs) == 122 and all(r["receiver"] != r["donor"] for r in rs), "receiver mismatch")
        n = sum(bool(int(r["own_ms"])) if i == j else int(r["completed"]) for r in rs)
        a.text(0.965, y, f"{n}/{len(rs)}", ha="right", va="center", weight="bold" if i != j else None)

    b.set_yscale("log")
    b.set(xlim=(-0.5, 8.52), ylim=(0.0006, 650), xticks=moments, xlabel="Seconds after exchange")
    b.set_yticks([0.001, 0.01, 0.1, 1, 10, 100], ["0.001", "0.01", "0.1", "1", "10", "100"])
    b.yaxis.set_minor_locator(NullLocator())
    b.grid(axis="y")
    b.axhline(2, color=MID, lw=0.72, dashes=(3, 2))
    rng = np.random.default_rng(0)
    for h in moments:
        rows = [r for r in observations if int(r["seconds"]) == h]
        v = np.array([float(r["separation_m"]) for r in rows])
        require(len(v) == 244 and min(v) > 0.0006 and max(v) < 650, "unexpected separation")
        q1, median, q3 = np.percentile(v, [25, 50, 75])
        b.scatter(h + rng.uniform(-0.215, 0.215, len(v)), v, s=1.43, c="#93a8b3", edgecolor="none", zorder=2)
        b.plot([h, h], [q1, q3], color=INK, lw=1.52, zorder=3)
        b.scatter([h], [median], s=15, facecolor=INK, edgecolor="white", lw=0.49, zorder=4)
    return fig


def recovery_data():
    summary = pairs.verify()
    source = HISTORY / "release_summary.json"
    require(sha(source) == PINS[source.name], "historical release summary changed")
    old = read(source)
    ds = pairs.load()
    # Preserve the original cluster definition and the varying number of retained pairs in each label.
    labels = defaultdict(list)
    for key, by_time in ds.items():

        def difference(h, records=by_time):
            a, b, c, d = records[h][0]
            return a + b - c - d

        labels[key[1:]].append(difference(8000) - difference(3000))
    group = [labels[k] for k in sorted(labels)]
    require(len(group) == 40, "missing cluster")
    seq = np.random.default_rng(0).integers(0, 40, (20000, 40))
    num = np.array(list(map(sum, group)))[seq].sum(axis=1)
    denom = 2 * np.array(list(map(len, group)))[seq].sum(axis=1)
    lo, hi = np.percentile(100 * num / denom, [2.5, 97.5])
    require([lo, hi] == old["interval"]["percentile_95"], "changed resampling interval")
    # The conditional distribution has a finite joint support. Plot exact inverse-CDF endpoints.
    lo, hi = resample.verify()["exact_percentile_pp"]
    controls = old["cells"]["immediate_0"]
    points = []
    for h in [1, 3, 8]:
        c = summary["overall"][str(h * 1000)]
        left, right = c["first_finishes"], c["second_finishes"]
        require(
            (left, right) == (old["cells"][f"own_{h}"]["finish"], old["cells"][f"exchange_{h}"]["finish"]),
            "plot and ledger disagree",
        )
        points.append((100 * left / 244, 100 * right / 244))
    effects = []
    for track in transitions.TRACK_PAIRS:
        change = summary["by_track"][track]["change_3_to_8"]["change_pp"]
        require(abs(change - old["by_track"][track]["change_pp"]) < 1e-10, "track contrast changed")
        effects.append(change)
    return (
        100 * controls["finish"] / controls["n"],
        points,
        effects,
        summary["overall"]["change_3_to_8"]["change_pp"],
        lo,
        hi,
    )


def recovery():
    start, values, effects, overall, lo, hi = recovery_data()
    fig = plt.figure(figsize=(WIDTH, 2.01))
    a = fig.add_axes([0.067, 0.226, 0.407, 0.615])
    b = fig.add_axes([0.680, 0.226, 0.31, 0.615])
    a.set_title("(a) Finished (%)", loc="left")
    b.set_title("(b) Gap change (pp)", loc="left")
    a.set(xlim=(-2, 102), xticks=[0, 25, 50, 75, 100], ylim=(-0.43, 3.45))
    a.set_yticks([3, 2, 1, 0], ["0 s", "1 s", "3 s", "8 s"])
    for i, (own, borrowed) in enumerate(values):
        y = 2 - i
        # Separate the markers only when they would otherwise overlap.
        offset = 0.11 if abs(own - borrowed) < 4 else 0.0
        a.plot([own, borrowed], [y + offset, y - offset], lw=0.9, color=MID, zorder=2)
        if offset:
            a.text(
                min(own, borrowed) - 5,
                y,
                f"{own - borrowed:.1f} pp".replace("-", "−"),
                fontsize=7.0,
                va="center",
                ha="right",
                color=INK,
            )
        else:
            a.text(
                (own + borrowed) / 2,
                y + 0.29,
                f"{own - borrowed:+.1f} pp",
                fontsize=7.0,
                va="center",
                ha="center",
                color=INK,
                bbox={"color": "white", "pad": 0.4},
            )
        a.plot(own, y + offset, "o", ms=4, mfc=INK, mec=INK, mew=0.2, label="Own" if i == 0 else None, zorder=3)
        a.plot(
            borrowed,
            y - offset,
            "s",
            ms=3.65,
            mfc="white",
            mec=INK,
            mew=0.82,
            label="Borrowed" if i == 0 else None,
            zorder=3,
        )
    a.plot(start, 3, "D", ms=4, color=MID, label="Immediate")
    fig.legend(loc="lower left", bbox_to_anchor=(0.005, 0.016), ncol=3, columnspacing=0.8, handletextpad=0.25)
    names = [f"{label(t)} ({n})" for t, n in transitions.TRACK_PAIRS.items()] + ["All (122)"]
    b.set_yticks(range(5, -1, -1), names)
    b.set(xlim=(-26, 92), xticks=[-20, 0, 20, 40, 60, 80], ylim=(-0.45, 5.46))
    b.axvline(0, color=MID, lw=0.7)
    b.axhline(0.5, color=PALE, lw=0.65)
    b.scatter(effects, range(5, 0, -1), s=16, c=MID, edgecolors="none", zorder=4)
    b.plot([lo, hi], [0, 0], color=INK, lw=1.4)
    b.plot([overall], 0, "D", ms=4.7, color=INK, zorder=4)
    b.set_xlabel("D(8) − D(3)")
    for axis in (a, b):
        bottom_only(axis)
    return fig


def screening():
    transitions.verify()
    records = read(OUT / "transitions/summary.json")["all"]
    stages = records["borrowed_8s_stage_by_3s"]
    order = ["early", "first_action", "first_prediction", "later_empty", "limit", "finish"]
    names = ["Playback", "Proposal", "Forecast", "Later pool", "Time limit", "Finish"]
    fig = plt.figure(figsize=(WIDTH, 2.01))
    a = fig.add_axes([0.177, 0.226, 0.295, 0.615])
    b = fig.add_axes([0.678, 0.226, 0.23, 0.615])
    fig.text(0.007, 0.901, "(a) After borrowing for 8 s", weight="bold", fontsize=8.1)
    fig.text(0.532, 0.901, "(b) Physics steps (billions)", weight="bold", fontsize=8.1)
    left = [stages[k]["finished_3s"] for k in order]
    right = [stages[k]["failed_3s"] for k in order]
    require(sum(left) + sum(right) == records["receivers"], "unclassified stops")
    ys = np.arange(5, -1, -1)
    a.barh(ys, left, color=INK, height=0.6, label="3 s success")
    a.barh(ys, right, left=left, color=PALE, height=0.6, label="3 s failure")
    for y, v, w in zip(ys, left, right, strict=True):
        a.text(v + w + 3, y, str(v + w), va="center", ha="left", fontsize=7.15)
    a.set_yticks(ys, names)
    a.set(xlim=(0, 130), xticks=[0, 25, 50, 75, 100], ylim=(-0.52, 5.52))
    a.axhline(2.5, color=MID, lw=0.48)
    fig.legend(
        *a.get_legend_handles_labels(),
        ncol=2,
        loc="lower left",
        bbox_to_anchor=(0.007, 0.012),
        columnspacing=0.7,
        handletextpad=0.3,
        fontsize=7.2,
    )
    cells = [records["cost"][x] for x in ("own_3s", "borrowed_3s", "own_8s", "borrowed_8s")]
    ys = np.array([3.3, 2.3, 1.0, 0])
    x0 = np.array([d["with_cutoffs"]["total_ticks"] for d in cells]) / 1e9
    x1 = np.array([d["without_cutoffs"]["total_ticks"] for d in cells]) / 1e9
    b.set_yticks(ys, ["Own 3 s", "Borrowed 3 s", "Own 8 s", "Borrowed 8 s"])
    b.set(xlim=(0, 4), xticks=range(5), ylim=(-0.53, 3.83))
    b.barh(ys, x0, color=INK, height=0.48, label="Used")
    b.barh(ys, x1 - x0, left=x0, color=PALE, height=0.48, label="Saved by cutoffs")
    for y, z, w in zip(ys, x0, x1, strict=True):
        b.text(4.08, y, f"{100 * (1 - z / w):.1f}%", ha="left", va="center", fontsize=7.15)
    fig.legend(
        *b.get_legend_handles_labels(),
        ncol=2,
        loc="lower left",
        bbox_to_anchor=(0.563, 0.012),
        fontsize=7.2,
        columnspacing=0.8,
    )
    for axis in a, b:
        bottom_only(axis)
    return fig


def expiry():
    """An empty pool can be triggered by controls intended only for lookahead."""
    events = checkpoints.verify()["delays"]
    fig = plt.figure(figsize=(WIDTH, 1.90))
    ax = fig.add_axes([0.218, 0.218, 0.584, 0.615])
    ticks = np.arange(len(events))[::-1]
    ax.set(
        xlim=(0, 4), xticks=[0, 1, 2, 3, 4], ylim=(-0.58, len(events) - 0.42), yticks=[], xlabel="Seconds since handoff"
    )
    bottom_only(ax)
    for x in (1, 2, 3):
        ax.axvline(
            x, color=("#627d89" if x == 1 else "#9fadb5"), lw=(0.8 if x == 1 else 0.5), ls=(0, (2.4, 1.9)), zorder=2.4
        )
    headers = [
        (-1.46, "Track", "left"),
        (-0.86, "Cut", "left"),
        (-0.16, "N", "right"),
        (0.50, "Action", "center"),
        (2.5, "Forecast", "center"),
        (4.52, "Stop", "right"),
        (5.20, "Full s", "right"),
    ]
    for x, title, side in headers:
        ax.text(x, 5.95, title, ha=side, va="bottom", weight="bold", fontsize=7.2)
    for event, y in zip(events, ticks, strict=True):
        delta = event["elapsed"] / 1000
        ax.barh(y, min(delta, 1), height=0.46, color=INK, linewidth=0)
        if delta > 1:
            ax.barh(y, delta - 1, left=1, height=0.46, color=PALE, linewidth=0)
        ax.plot([delta, delta], [y - 0.30, y + 0.30], lw=1, color=INK, zorder=3)
        for x, value, side in [
            (-1.46, label(event["track"]), "left"),
            (-0.86, f"{event['cut'] // 1000} s", "left"),
            (-0.16, event["pools"], "right"),
            (4.52, f"{delta:.3f}", "right"),
            (5.20, event["full_seconds"], "right"),
        ]:
            ax.text(x, y, value, ha=side, va="center", fontsize=7.3)
    return fig


PLOTS = {"crossing": crossing, "recovery": recovery, "screening": screening, "expiry": expiry}


def render(key, write=False, preview=None):
    with mpl.rc_context(STYLE):
        fig = PLOTS[key]()
        fig.canvas.draw()
        for text in fig.findobj(mpl.text.Text):
            if not text.get_visible() or not text.get_text().strip():
                continue
            extent = text.get_window_extent(fig.canvas.get_renderer())
            if extent.width == 0 or extent.height == 0:
                continue
            require(
                extent.x0 >= -1 and extent.x1 <= fig.bbox.x1 + 1 and extent.y0 >= -1 and extent.y1 <= fig.bbox.y1 + 1,
                f"text beyond {key} bounds: {text.get_text()}",
            )
        stream = io.BytesIO()
        fig.savefig(stream, format="pdf", metadata={"CreationDate": None, "ModDate": None, "Creator": "Matplotlib"})
        if preview:
            preview.mkdir(exist_ok=True, parents=True)
            fig.savefig(preview / f"{key}.png", dpi=220)
        plt.close(fig)
        path = FIGURES / f"{key}.pdf"
        if write:
            path.write_bytes(stream.getvalue())
        if write or not preview:
            require(path.read_bytes() == stream.getvalue(), f"stale figure {path.name}")
        print(key, len(stream.getvalue()), "bytes")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--figure", choices=PLOTS)
    p.add_argument("--preview", type=Path)
    args = p.parse_args()
    for key in [args.figure] if args.figure else PLOTS:
        render(key, args.write, args.preview)
