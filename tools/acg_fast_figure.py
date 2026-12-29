"""Paired differences in sharing and rule performance for earlier and fresh searches."""

import argparse
from pathlib import Path

import acg_results_figures as gfx
from acg_report_io import OUT, label, read, require

INK = gfx.INK
SECOND = "#496a7a"


def differences(row):
    n = row["n"]
    require(n % 2 == 0 and n > 0, "invalid sample")
    gaps = row["last"] - row["first"], row["probe_last"]["finishes"] - row["fast_last"]["finishes"]
    require(all(abs(delta) <= n for delta in gaps) and 2 * abs(gaps[0]) <= n, "inconsistent counts")
    return (n // 2, *(100 * x / n for x in gaps))


def groups():
    past = read(OUT / "layouts/ending-summary.json")
    latest = read(OUT / "fast/summary.json")["panels"]
    rows = []
    for panel in ("Five", "Nine"):
        earlier = past[panel]["source"]
        tracks = sorted(earlier["tracks"])
        for track in [*tracks, panel]:
            previous = earlier["tracks"][track] if track in tracks else earlier["all"]
            current = latest[track]["performance"]
            fresh = differences(current) if current else (0, None, None)
            caption = label(track) if track in tracks else panel
            rows.append((caption, differences(previous), fresh))
            require(fresh[0] == latest[track]["selection"]["eligible"], "eligible count")
        require(sum(latest[t]["selection"]["eligible"] for t in tracks) == fresh[0], "group sizes")
    require(
        len(rows) == 16
        and sum(r[2][0] for r in rows if r[0] in ("Five", "Nine")) == latest["All"]["selection"]["eligible"],
        "track count",
    )
    return rows


def frame(rows):
    fig = gfx.plt.figure(figsize=(6.1, 4.42))
    text = fig.add_axes([0.01, 0.112, 0.222, 0.756])
    text.set(xlim=(0, 1), ylim=(-0.53, 16.12))
    text.axis("off")
    panels = []
    data = [abs(q[2]) for _, left, right in rows for q in (left, right) if q[0]]
    extent = 50 if max(data) <= 50 else 100
    for j, (name, limit) in enumerate((("Last minus First", 50), ("Probe minus Fast", extent))):
        ax = fig.add_axes([0.266 + j * 0.38, 0.112, 0.33, 0.756])
        ax.set(
            xlim=(-limit * 1.07, limit * 1.07),
            ylim=text.get_ylim(),
            xticks=[-limit, -limit // 2, 0, limit // 2, limit],
            yticks=[],
        )
        ax.spines["left"].set_visible(False)
        ax.set_title(name, fontsize=8.9, pad=6)
        ax.grid(axis="x", color="#c8d5da")
        ax.axvline(0, linewidth=0.8, zorder=1, color=SECOND)
        ax.tick_params(labelsize=7.6)
        panels.append(ax)
    for x, title in [(0, "Track"), (0.60, "Old"), (0.94, "New")]:
        text.text(x, 16.43, title, ha="left" if x == 0 else "right", va="bottom", fontsize=8.3, weight="bold")
    for i, (tag, old, new) in enumerate(rows):
        y = 15 - i + (0.58 if i < 6 else 0)
        pooled = tag in ("Five", "Nine")
        if pooled:
            text.fill_between([0, 4.4], y - 0.47, y + 0.47, facecolor="#e7eff3", linewidth=0, clip_on=False, zorder=-2)
        for x, v in [(0, tag), (0.60, old[0]), (0.94, new[0])]:
            text.text(
                x,
                y,
                str(v),
                ha="left" if x == 0 else "right",
                va="center",
                fontsize=8.0,
                weight="bold" if pooled else "normal",
            )
        for j, ax in enumerate(panels, 1):
            ax.patch.set_visible(False)
            if new[0]:
                ax.plot([old[j], new[j]], [y + 0.18, y - 0.18], lw=1, solid_capstyle="round", color=SECOND, zorder=2)
            ax.plot(old[j], y + 0.18, "o", ms=5.1, mfc="white", mec=INK, mew=1.0, zorder=3)
            if new[0]:
                ax.plot(new[j], y - 0.18, "D", ms=4.1, mfc=INK, mew=0.0, zorder=4)
    key = fig.add_axes([0.04, 0.922, 0.92, 0.07])
    key.set(xlim=(0, 1), ylim=(0, 1))
    key.axis("off")
    for x, text, mark, face in (
        (0.05, "Old · slowest starting lap", "o", "white"),
        (0.55, "New · fastest starting lap", "D", INK),
    ):
        key.plot(x, 0.54, mark, ms=5, mfc=face, mec=INK, mew=1.0)
        key.text(x + 0.025, 0.54, text, ha="left", va="center", fontsize=8.4)
    fig.text(0.623, 0.009, "Difference in percentage points", ha="center", va="bottom", fontsize=8.2)
    return fig


def render(write=False, preview=None):
    rows = groups()
    gfx.PLOTS["sharing-contrast"] = lambda: frame(rows)
    gfx.render("sharing-contrast", write, preview)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--preview", type=Path)
    args = p.parse_args()
    render(args.write, args.preview)
