"""Generate the manuscript's two monochrome vector figures from the audit tables.

All sizes refer to the LNCS text width (122 mm). The PDF metadata has no clock
fields, so regenerating with the pinned plotting environment is deterministic.
"""

import argparse
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/paper/acg2027/figures"
RESEARCH = ROOT / "results/research"
WIDTH = 12.2/2.54
TRACKS = ["summer-5", "winter-3", "winter-5", "desert-1", "summer-7"]
LABELS = ["Summer 5", "Winter 3", "Winter 5", "Desert 1", "Summer 7"]
MPL = {
    "font.family": "DejaVu Sans", "font.size": 7.4, "axes.titlesize": 8, "axes.titleweight": "bold",
    "axes.titlepad": 4, "axes.labelsize": 7.4, "axes.labelpad": 2.5,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": .55,
    "axes.axisbelow": True, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "xtick.major.size": 2, "ytick.major.size": 2, "xtick.major.pad": 2, "ytick.major.pad": 2,
    "xtick.major.width": .5, "ytick.major.width": .5, "legend.fontsize": 7,
    "grid.color": ".86", "grid.linewidth": .45, "pdf.fonttype": 42, "pdf.compression": 9,
}


def save(fig, target):
    fig.savefig(target, metadata={"CreationDate": None, "ModDate": None, "Creator": "Matplotlib"})
    plt.close(fig)


def timecourse(runs, events, arm):
    """Stepwise median and quartiles at every distinct accepted update, including time zero."""
    matching = runs[(runs.cohort == "human") & (runs.arm == arm)]
    assert len(matching) == 10 and all(matching.budget_ticks == 3_000_000_000)
    times = np.unique(np.r_[0, events[events.run.isin(matching.run)].ticks, 3_000_000_000])
    values = []
    for r in matching.itertuples():
        change = events[events.run == r.run]
        at = np.searchsorted(change.ticks.to_numpy(), times, side="right") - 1
        assert min(at) >= 0 and len(change) == at[-1] + 1
        values.append(r.base_ms - change.ms.to_numpy()[at])
    return times/1e9, *np.percentile(values, [25, 50, 75], axis=0)


def replay_figure(runs, out):
    raw = pd.read_csv(RESEARCH / "acg-audit/probe_counts.csv")
    probe = raw[(raw.profile == "summer-5-human") & (raw["mode"] == "open")]
    assert len(probe) == 488 and probe.changed.sum() == 30880
    bins = probe.groupby(probe.t // 1000)[["changed", "finishes", "tied"]].sum()
    finishes = 100 * bins.finishes / bins.changed
    changed = 100 * (bins.finishes - bins.tied) / bins.changed
    events = pd.read_csv(RESEARCH / "acg-audit/updates.csv")
    edits = events[events.run.isin(runs[(runs.cohort == "human") & (runs.arm == "a0")].run)].window.dropna()
    assert len(edits) == 167
    fig = plt.figure(figsize=(WIDTH, 2.04))
    ax = fig.add_axes([.102, .495, .412, .389])
    hist = fig.add_axes([.102, .172, .412, .235])
    perf = fig.add_axes([.645, .172, .344, .712])
    ax.set_title("(a) Editing the start lap", loc="left")
    ax.set(ylabel="Edits (%)", ylim=(0, 105), yticks=[0, 50, 100])
    ax.set_xticks([])
    ax.grid(axis="y")
    ends = np.r_[np.arange(len(bins)), 48.8]
    ax.stairs(finishes, ends, color=".73", fill=True, label="Finish")
    ax.stairs(changed, ends, color="black", linewidth=1.1, label="Changed time")
    ax.legend(loc="upper left", frameon=False, handlelength=1.6, handletextpad=.5, labelspacing=.12, borderaxespad=.08)
    hist.hist(edits/1000, bins=np.arange(51), color=".25", edgecolor="none")
    hist.set(xlabel="Window start (s)", ylabel="Accepts", xticks=np.arange(0, 51, 10))
    hist.set_yticks([0, 20, 40] if np.histogram(edits/1000, bins=np.arange(51))[0].max() >= 40 else [0, 10, 20])
    for panel in (ax, hist):
        panel.set_xlim(0, 50)
        panel.axvline(40.5, color="black", linestyle=(0, (2.3, 2)), linewidth=.75)
    perf.set_title("(b) Verified gain", loc="left")
    perf.set(xlabel="Billion simulation ticks", ylabel="Time saved (ms)", xlim=(0, 3.03), ylim=(0, 100),
             xticks=np.arange(4), yticks=np.arange(0, 101, 20))
    perf.grid(axis="y")
    for method, color, fmt in [("a0", ".37", "--"), ("m1", "black", "-")]:
        ticks, low, median, high = timecourse(runs, events, method)
        perf.fill_between(ticks, low, high, step="post", color=".81", edgecolor="none")
        perf.step(ticks, median, color=color, linestyle=fmt, linewidth=1.2, where="post")
    perf.text(2.98, 92, "Forward", ha="right", va="center")
    perf.text(2.98, 30, "Fixed", ha="right", va="center")
    save(fig, out / "replay.pdf")


def comparison_figure(runs, out):
    data = runs[runs.cohort == "mechanism"].copy()
    data["completion"] = 100 * data.finished / data.passes
    pct = data.groupby(["track", "arm"]).completion.median().unstack()
    diff = pd.read_csv(RESEARCH / "acg2027/pairs.csv")
    fig = plt.figure(figsize=(WIDTH, 2.30))
    ax = fig.add_axes([.156, .164, .47, .65])
    rate = fig.add_axes([.705, .164, .27, .65])
    ys = np.arange(5)[::-1]
    styles = dict(standard=dict(marker="^", edgecolor="black", facecolor="white"),
                  single=dict(marker="o", edgecolor="black", facecolor=".1"),
                  multi=dict(marker="s", edgecolor="black", facecolor="white"))
    for panel in (ax, rate):
        panel.set(ylim=(-.5, 4.5), yticks=ys)
        panel.tick_params(axis="y", length=0, pad=5)
        panel.spines.left.set_visible(False)
        for i in (1, 3):
            panel.axhspan(i-.49, i+.49, color=".94", linewidth=0, zorder=-3)
        panel.grid(axis="x")
    ax.set_yticklabels(LABELS)
    rate.set_yticklabels([])
    ax.set_title("(a) Gain over Standard", loc="left")
    rate.set_title("(b) Pass finishes", loc="left")
    ax.set(xlim=(-103, 103), xlabel="Paired difference (ms)")
    ax.xaxis.set_major_locator(MultipleLocator(50))
    rate.set(xlabel="Median (%)", xlim=(-3, 103), xticks=[0, 25, 50, 75, 100])
    ax.axvline(0, c="black", linewidth=.8, zorder=1)
    for track, y in zip(TRACKS, ys, strict=True):
        for name, comparison, dy in [("single", "single-standard", .205), ("multi", "F2-standard", -.27)]:
            d = diff[(diff.comparison == comparison) & (diff.track == track)].sort_values("diff_ms")
            x = d.diff_ms.to_numpy()
            assert len(x) == 5
            yy = np.full(5, y + dy)
            # Each track has about 21.5 pt of height. Keep centres 4.2 pt
            # apart within each cluster of two or three overlapping marks.
            for cluster in np.split(np.arange(5), np.where(np.diff(x) > 6)[0] + 1):
                yy[cluster] += .195 * (np.arange(len(cluster)) - (len(cluster) - 1)/2)
            ax.scatter(x, yy, s=9, linewidths=.6, **styles[name], zorder=3)
        for name, arm, dy in [("standard", "g1-pulse", .25), ("single", "g1-pulse-tube", 0),
                              ("multi", "g1-pulse-ss", -.25)]:
            rate.scatter(pct.loc[track, arm], y+dy, s=12, linewidths=.65, **styles[name], zorder=3)
    handles = [Line2D([], [], color="black", marker=v["marker"], markerfacecolor=v["facecolor"],
                      markeredgewidth=.7, markersize=3.8, linewidth=0, label=k.title())
               for k, v in styles.items()]
    fig.legend(handles=handles, loc="upper center", ncol=3, bbox_to_anchor=(.53, 1.02),
               frameon=False, columnspacing=2.0, handlelength=1, handletextpad=.3)
    save(fig, out / "scores.pdf")


def figures(out=OUT):
    out.mkdir(parents=True, exist_ok=True)
    runs = pd.read_csv(RESEARCH / "acg2027/runs.csv")
    with mpl.rc_context(MPL):
        replay_figure(runs, out)
        comparison_figure(runs, out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=OUT)
    figures(ap.parse_args().out)
