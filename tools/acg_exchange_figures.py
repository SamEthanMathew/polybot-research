"""Vector graphics at the LNCS text width, with no game assets or external fonts."""

import argparse

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import NullLocator

if __package__:
    from . import acg_exchange as x
    from . import acg_penalty_figures as figure
else:
    import acg_exchange as x
    import acg_penalty_figures as figure

DOC = x.release.PLAN.parent
WIDTH = figure.WIDTH
OUT = x.OUT
s = x.s


def crossing():
    """Bars represent the two sources. Dots at each elapsed tick need no interpolation."""
    pairs, arms = x.release.source()
    data = x.profiles(pairs, arms)
    fig = plt.figure(figsize=(WIDTH, 1.83))
    a = fig.add_axes([0.004, 0.091, 0.449, 0.74])
    b = fig.add_axes([0.563, 0.242, 0.429, 0.59])
    a.axis("off")
    a.set(xlim=(0, 1), ylim=(0, 1))
    a.set_title("(a) Finishes after replay", loc="left")
    b.set_title("(b) Separation in m (log scale)", loc="left")
    a.text(0.134, 0.865, "Up to b", ha="center")
    a.text(0.435, 0.865, "After b", ha="center")
    a.text(0.959, 0.865, "Finished", ha="right")
    a.plot([0.245, 0.245], [0.09, 0.795], color=".28", lw=0.55)
    a.text(0.245, 0.031, "Exchange", ha="center", va="top", size=7)

    def bar(x0, x1, y, j):
        ink, background = ("white", ".12") if j == 0 else (".05", ".81")
        a.fill_between([x0, x1], y - 0.074, y + 0.074, color=background, linewidth=0)
        a.text(0.5 * (x0 + x1), y, "A" if j == 0 else "B", ha="center", va="center", color=ink, weight="bold")

    for at, (i, j) in enumerate([(0, 0), (0, 1), (1, 0), (1, 1)]):
        y = 0.707 - 0.176 * at
        bar(0.03, 0.233, y, i)
        bar(0.257, 0.621, y, j)
        successes = sum(p[x.ARMS[j]]["self" if i == j else "cross"] is not None for p in pairs.values())
        a.text(0.957, y, f"{successes}/{len(pairs)}", ha="right", va="center", weight="bold" if i != j else "normal")
    b.set_yscale("log")
    b.set(xlim=(-0.49, 8.51), ylim=(0.0006, 650), xticks=x.MOMENTS)
    b.set_yticks([0.001, 0.01, 0.1, 1, 10, 100], ["0.001", "0.01", "0.1", "1", "10", "100"])
    b.yaxis.set_minor_locator(NullLocator())
    b.grid(axis="y", color=".84", lw=0.47)
    b.set_xlabel("Seconds after exchange")
    rng = np.random.default_rng(0)
    b.axhline(2, color=".25", dashes=(3, 2), lw=0.68)
    for h in x.MOMENTS:
        v = [r[h]["d"] for r in data.values()]
        quartiles = np.percentile(v, [25, 50, 75])
        b.scatter(h + rng.uniform(-0.225, 0.225, len(v)), v, s=1.24, c=".67", edgecolors="none", zorder=2)
        b.plot([h, h], [quartiles[0], quartiles[2]], color="black", lw=1.52, zorder=4)
        b.scatter([h], [quartiles[1]], s=15, facecolor="black", edgecolor="white", lw=0.48, zorder=5)
    return fig


def transfer():
    fig = figure.transfer_figure(s.read(s.OUT / "transfer_summary.json"))
    fig.axes[0].set_yticks([-25, 0, 25, 50, 75, 100])
    return fig


def recovery():
    """Paired proportions at the observed durations and the advance-specified gap change."""
    summary = s.read(OUT / "release_summary.json")
    overall = summary["overall"]
    cells = summary["cells"]
    figure_data = []
    for h in x.DURATIONS:
        c = overall[str(h)]
        assert c["first"] == cells[f"own_{h}"]["finish"]
        assert c["second"] == cells[f"exchange_{h}"]["finish"]
        assert c["n"] == 244
        figure_data.append((100 * c["first"] / c["n"], 100 * c["second"] / c["n"]))
    start = cells["immediate_0"]
    assert start["n"] == 244
    fig = plt.figure(figsize=(WIDTH, 1.99))
    a = fig.add_axes([0.100, 0.211, 0.382, 0.638])
    b = fig.add_axes([0.678, 0.211, 0.303, 0.638])
    a.set_title("(a) Finished (%)", loc="left")
    b.set_title("(b) Gap change (pp)", loc="left")
    a.set_yticks([3, 2, 1, 0], ["0 s", "1 s", "3 s", "8 s"])
    a.set(xlim=(-2, 102), xticks=[0, 25, 50, 75, 100], ylim=(-0.45, 3.53))
    a.set_ylabel("Playback duration")
    a.grid(axis="x")
    for i, (own, other) in enumerate(figure_data):
        y = 2 - i
        # Size marks to keep the closest pair (1 s) separate without shifting either coordinate.
        a.plot([own, other], [y, y], lw=0.78, color=".40", zorder=2)
        a.plot(own, y, "o", ms=2.8, mfc="black", mec="black", mew=0.25, label="Own" if i == 0 else None, zorder=3)
        a.plot(other, y, "s", ms=2.9, mfc="white", mec=".1", mew=0.56, label="Other" if i == 0 else None, zorder=3)
    a.plot(100 * start["finish"] / start["n"], 3, "D", ms=4, color=".38", label="Immediate")
    fig.legend(
        loc="lower left",
        bbox_to_anchor=(0.023, 0.004),
        frameon=False,
        ncol=3,
        columnspacing=0.9,
        handletextpad=0.23,
        handlelength=1.15,
        borderpad=0.06,
        borderaxespad=0.05,
    )
    tracks = summary["by_track"]
    rows = [tracks[t] for t in s.DEV] + [overall]
    effects = [r["change_pp"] for r in rows]
    names = [t[0].upper() + t[-1] for t in s.DEV] + ["All pairs"]
    labels = [f"{name} ({r['3']['n'] // 2})" for name, r in zip(names, rows, strict=True)]
    assert sum(r["3"]["n"] for r in rows[:-1]) == rows[-1]["3"]["n"]
    lo, hi = summary["interval"]["percentile_95"]
    vmin = min(*effects, lo, 0)
    vmax = max(*effects, hi, 0)
    step = next(delta for delta in (5, 10, 20, 25, 50, 100) if (vmax - vmin) / delta <= 3.8)
    left = step * int(np.floor(vmin / step))
    right = step * int(np.ceil(vmax / step))
    b.set_yticks(range(5, -1, -1), labels)
    b.set(xlim=(left - step * 0.23, right + step * 0.23), xticks=np.arange(left, right + 1, step), ylim=(-0.48, 5.49))
    b.grid(axis="x")
    b.axvline(0, color=".35", lw=0.7)
    b.axhline(0.5, color=".76", lw=0.5)
    b.scatter(effects[:-1], range(5, 0, -1), s=16, c=".25", edgecolors="none", zorder=4)
    b.plot([lo, hi], [0, 0], color="black", lw=1.2, zorder=2)
    b.plot(effects[-1], 0, "D", ms=4.3, color="black", zorder=3)
    for axis in (a, b):
        axis.tick_params(axis="y", length=0, pad=3)
        axis.spines.left.set_visible(False)
    b.set_xlabel("D(8) − D(3)")
    return fig


def timeline():
    """Technical companion only. Actual elapsed ticks for the second car in the opening example."""
    original = min(x.release.source()[0])
    assert original == ("desert-1", 7, 0)
    cells = {
        (v["h"], v["mode"]): v
        for v in s.read(OUT / "release.json")["rows"]
        if not v["control"] and x.key(v) == original and v["receiver"] == "once"
    }
    order = [(0, "immediate")] + [(1000 * h, m) for h in x.DURATIONS for m in ("own", "exchange")]
    assert set(cells) == set(order)
    fig = plt.figure(figsize=(6.07, 2.35))
    a = fig.add_axes([0.151, 0.175, 0.620, 0.691])
    labels = []
    y = [7.7, 6.3, 5.3, 3.9, 2.9, 1.5, 0.5]
    a.set(ylim=(-0.05, 8.3), xlim=(0, 25.93), xticks=[0, 2, 4, 9, 15, 20, 25], xlabel="Elapsed time from start (s)")
    a.grid(axis="x")
    a.spines["left"].set_visible(False)
    a.tick_params(axis="y", length=0, pad=5)
    colours = ("#282E31", "#A5BAC0", "#155865")
    for (h, mode), pos in zip(order, y, strict=True):
        q = cells[h, mode]
        assert q["b"] == 1000 and q["prefix_ticks"] == q["b"] + h
        start, stop, end = q["b"] / 1000, q["prefix_ticks"] / 1000, q["end_frame"] / 1000
        assert start <= stop <= end < 26
        labels.append("Immediate" if not h else ("Own" if mode == "own" else "Other") + f" {h // 1000} s")
        for j, (left, right) in enumerate(((0, start), (start, stop), (stop, end))):
            if left != right:
                a.barh(pos, right - left, height=0.64, left=left, color=colours[j], lw=0)
        text = {"limit": "Time limit", "no_candidate": "Empty pool"}.get(q["terminal"])
        if text:
            a.plot(end, pos, "x", ms=5, mew=1.1, color=".08", clip_on=False)
        else:
            assert q["finish_ms"] == q["end_frame"]
            text = f"{end:.3f} s"
        a.text(26.38, pos, text, ha="left", va="center", size=8)
    a.set_yticks(y, labels, fontsize=8)
    from matplotlib.patches import Patch

    titles = ["Once prefix", "Fixed playback", "Fresh search"]
    a.legend(
        handles=[Patch(facecolor=c, label=t) for c, t in zip(colours, titles, strict=True)],
        ncols=3,
        frameon=False,
        fontsize=8,
        loc="lower left",
        bbox_to_anchor=(-0.012, 1.015),
        borderaxespad=0,
        handlelength=1.2,
        handletextpad=0.42,
        columnspacing=1.36,
    )
    a.text(26.38, 8.88, "Outcome", size=8, weight="bold", ha="left", va="center")
    return fig


def main():
    plots = dict(crossing=crossing, recovery=recovery, transfer=transfer, timeline=timeline)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--only", choices=sorted(plots))
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    for name, fn in plots.items():
        if args.only and name != args.only:
            continue
        dest = DOC / "figures" / (name + ".pdf")
        with mpl.rc_context(figure.original.MPL):
            buf = figure.pdf(fn())
        if args.write:
            dest.write_bytes(buf)
        else:
            assert dest.read_bytes() == buf, name
        print("Wrote" if args.write else "Reproduced", dest.name)


if __name__ == "__main__":
    main()
