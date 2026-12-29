"""Generate the two additional LNCS figures using the checked study summaries.

All numbers are computed from the reduced outputs. The graphics have the same
physical text width and embedded fonts as Figures 1 and 3 in acg_figures.py.
"""

import argparse
import io

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import MaxNLocator

if __package__:
    from . import acg_figures as original
    from . import acg_penalty_analysis as study
    from .acg_horizon_analysis import CUTS
else:
    import acg_figures as original
    import acg_penalty_analysis as study
    from acg_horizon_analysis import CUTS

WIDTH = original.WIDTH
FOLDER = study.PAPER / "figures"
METADATA = {"CreationDate": None, "ModDate": None, "Creator": "Matplotlib"}


def pdf(fig):
    # Fail rather than silently crop a label or a legend.
    fig.canvas.draw()
    bbox = fig.get_tightbbox(fig.canvas.get_renderer())
    w, h = fig.get_size_inches()
    assert bbox.x0 >= -0.01 and bbox.y0 >= -0.01 and bbox.x1 <= w + 0.01 and bbox.y1 <= h + 0.01, (bbox, w, h)
    buf = io.BytesIO()
    fig.savefig(buf, format="pdf", metadata=METADATA)
    plt.close(fig)
    return buf.getvalue()


def curves(summary):
    sections = [summary["forward"][str(h)]["all"] for h in CUTS]
    assert all(s["outputs"] == 183 and s["matches"] + s["misses"] == 183 for s in sections)
    assert all(summary["intact"][str(h)]["all"]["matched"]["finishes"] == 6 for h in CUTS)
    series = {}
    for method in ("clock", "aligned", "matched"):
        rows = [s[method] for s in sections]
        assert all(0 <= r["gains"] <= r["finishes"] <= r["attempts"] <= 183 for r in rows)
        assert all(r["gain_fraction"] == r["gains"] / 183 for r in rows)
        for s, r in zip(sections, rows, strict=True):
            assert r["attempts"] == (s["matches"] if method == "matched" else 183)
        series[method] = {name: np.array([100 * r[name] / 183 for r in rows]) for name in ("finishes", "gains")}
    return series


def horizon_figure(summary):
    """The horizontal scale is log2 to expand the short end. Same 183 observations throughout."""
    data = curves(summary)
    fig = plt.figure(figsize=(WIDTH, 1.58))
    axes = [fig.add_axes([left, 0.235, 0.405, 0.508]) for left in (0.072, 0.573)]
    styles = {
        "clock": dict(label="Original clock", color=".44", ls=(0, (2, 1.8)), marker="s", mfc="white", ms=3.6),
        "aligned": dict(label="Repeated alignment", color=".22", ls=(0, (5, 2)), marker="^", mfc="white", ms=3.7),
        "matched": dict(label="Matched row", color="black", ls="-", marker="o", mfc="black", ms=2.8),
    }
    x = np.array(CUTS) / 1000
    for panel, stat, title in zip(
        axes, ["finishes", "gains"], ["(a) Finished (%)", "(b) Beat the start (%)"], strict=True
    ):
        panel.set_title(title, loc="left", pad=3)
        panel.set_xscale("log", base=2)
        panel.set_xticks([0.5, 1, 2, 4, 8, 16], ["0.5", "1", "2", "4", "8", "16"])
        panel.set(xlim=(18, 0.45), ylim=(-5, 105), yticks=[0, 25, 50, 75, 100])
        panel.spines.bottom.set_visible(False)
        panel.grid(axis="y")
        for method, style in styles.items():
            panel.plot(x, data[method][stat], lw=0.82, mew=0.66, **style)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(
        handles[::-1],
        labels[::-1],
        ncol=3,
        frameon=False,
        handlelength=2,
        handletextpad=0.55,
        columnspacing=1.8,
        borderpad=0,
        loc="upper center",
        bbox_to_anchor=(0.5, 1.025),
    )
    fig.text(0.525, 0.013, "Seconds left on the starting clock (log scale)", ha="center", va="bottom")
    return fig


def paired(summary):
    names = study.stats.TRACKS
    values = np.asarray([summary["tracks"][name]["differences_ms"] for name in names])
    assert values.shape == (11, 5) and values.dtype.kind == "i"
    assert values.mean() == summary["mean_ms"]
    for row, name in zip(values, names, strict=True):
        panel = summary["tracks"][name]
        assert panel["mean_ms"] == row.mean()
        assert [panel[k] for k in ("wins", "ties", "losses")] == [(row > 0).sum(), (row == 0).sum(), (row < 0).sum()]
    return names, values


def transfer_figure(summary):
    """Every pair has a separate horizontal slot. The mean has its own slot even for all ties."""
    names, values = paired(summary)
    labels = [name[0].upper() + name.split("-")[1] for name in names]
    fig = plt.figure(figsize=(WIDTH, 1.36))
    panel = fig.add_axes([0.105, 0.167, 0.886, 0.669])
    panel.set_xticks(range(12), [*labels, "All"])
    panel.tick_params(axis="x", length=0, pad=3)
    panel.set(xlim=(-0.51, 11.5), ylabel="Difference (ms)")
    panel.spines.bottom.set_visible(False)
    ymin, ymax = min(-1, int(values.min())), max(1, int(values.max()))
    pad = 0.085 * (ymax - ymin)
    panel.set_ylim(ymin - pad, ymax + pad)
    panel.yaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))
    panel.grid(axis="y", lw=0.42)
    for i in range(1, 11, 2):
        panel.axvspan(i - 0.5, i + 0.5, color=".944", lw=0, zorder=-3)
    panel.axhline(0, color=".30", lw=0.72, zorder=1)
    panel.axvline(10.5, color=".55", lw=0.55)
    x = np.arange(11)
    panel.scatter(
        (x[:, None] + np.linspace(-0.355, 0.157, 5)).ravel(),
        values.ravel(),
        s=5.9,
        edgecolors=".12",
        linewidth=0.61,
        facecolors="white",
        label="Pair",
        zorder=2,
    )
    panel.scatter(
        np.r_[x + 0.338, 11],
        np.r_[values.mean(axis=1), values.mean()],
        s=11,
        marker="D",
        c="black",
        edgecolors="none",
        label="Mean",
        zorder=3,
    )
    fig.legend(
        loc="upper left",
        bbox_to_anchor=(0.091, 1.016),
        frameon=False,
        ncol=2,
        columnspacing=1.02,
        handletextpad=0.12,
        handlelength=1.15,
        borderpad=0,
    )
    fig.text(0.985, 0.929, "Positive values favour Relaxed", ha="right", va="center")
    return fig


def outputs(only=None):
    files = {}
    with mpl.rc_context(original.MPL):
        if only in (None, "horizon"):
            data = study.read(study.OUT / "horizon_summary.json")
            files[FOLDER / "horizon.pdf"] = pdf(horizon_figure(data))
        if only in (None, "transfer"):
            data = study.read(study.OUT / "transfer_summary.json")
            files[FOLDER / "transfer.pdf"] = pdf(transfer_figure(data))
    return files


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--only", choices=("horizon", "transfer"))
    args = cli.parse_args()
    for path, data in outputs(args.only).items():
        if args.write:
            path.write_bytes(data)
        assert path.read_bytes() == data, path
        print(f"Reproduced {path.name} with embedded fonts from numerical data.")
