"""Read the only fallback case with a timely crossing of the threatened checkpoint."""

from __future__ import annotations

import argparse
import csv
import io
from collections import Counter
from pathlib import Path

from acg_report_io import DOC, OUT, read, require

FOLDER = OUT / "fallback"
PLOT = DOC / "manuscript/figures/replanned-crossing.pdf"


def row_id(row):
    return (row["track"], int(row["seed"]), int(row["worker"]), row["receiver"], int(row["h"]), row["mode"])


def verify():
    """Cross-check reported crossings, forecasts, commitments and the exceptional pool."""
    events = list(csv.DictReader((FOLDER / "events.csv").read_text().splitlines()))
    admitted = [e for e in events if int(e["winner"]) >= 0]
    first = [e for e in admitted if e["event"] == "1"]
    waived = [e for e in admitted if e["predicted_status"] == "on_time"]
    require((len(first), len(admitted), len(waived)) == (241, 637, 1), "crossing chronology")
    e = waived[0]
    key = row_id(e)
    require(key == ("summer-5", 11, 2, "once", 3000, "exchange") and e["event"] == "1", "unexpected crossing")
    attempts = read(FOLDER / "empty/results.json")["jobs"]
    restored = []
    counts = Counter()
    for job in attempts:
        row = job["row"]
        require(row_id(row) == tuple(job["job"]) and row["terminal"] == "no_candidate", "wrong recovery population")
        blocked = False
        for d in row["path"]:
            blocked |= not d["long_count"]
            if not blocked or d["index"] < 0:
                continue
            if d["long_count"]:
                restored.append(row_id(row))
            counts["long" if d["long_count"] else "short"] += 1
    require(counts == {"short": 637, "long": 5} and set(restored) == {key}, "ordinary decision after fallback")
    r = next(a["row"] for a in attempts if tuple(a["job"]) == key)
    path = r["path"]
    require([p["a"] for p in path] == list(range(4000, 16000, 1000)), "clock")
    require([p["long_count"] for p in path] == [129, 129, 0, 6, 129, 129, 129, 129, 0, 0, 0, 0], "long admissibility")
    require([p["short_count"] for p in path] == [129] * 11 + [0], "short admissibility")
    require([p["index"] for p in path[2:4]] == [38, 31], "selected candidates")
    require(r["checkpoint_limits"][:2] == [9623, 15235] and r["end_frame"] == 15000, "deadlines")
    require(r["committed_crossings"] == [dict(cp=0, frame=7828)], "actual crossing")
    for p in path:
        if p["long_count"]:
            continue
        cp = p["cp_start"]
        deadline = r["checkpoint_limits"][cp]
        require(
            len(p["slots"]) == 129
            and all((v["cp"], v["deadline"], v["frame"]) == (cp, deadline, deadline + 1) for v in p["slots"]),
            "projected miss",
        )
    return r


def draw(row, *, write=False, preview=None):
    import acg_results_figures as style
    from matplotlib.patches import Rectangle

    plt = style.plt
    ink, slate, pale = style.INK, style.MID, style.PALE
    light = "#eff3f5"
    with style.mpl.rc_context(style.STYLE | {"font.size": 8.7}):
        fig = plt.figure(figsize=(6.45, 2.97))
        ax = fig.add_axes([0.184, 0.02, 0.803, 0.96])
        ax.set(xlim=(3.92, 16.03), ylim=(-0.2, 6.95))
        ax.set_axis_off()
        path = row["path"]
        start = path[0]["a"] / 1000
        crossing = row["committed_crossings"][0]["frame"] / 1000
        first = next(p for p in path if p["long_count"] == 0)
        reject = first["a"] / 1000
        stop = first["slots"][0]["frame"] / 1000
        end = row["end_frame"] / 1000
        next_stop = path[-1]["slots"][0]["frame"] / 1000

        def side(y, name):
            ax.text(3.80, y, name, ha="right", va="center", weight="bold", fontsize=8)

        for tick in range(int(start), int(end) + 1):
            ax.plot([tick, tick], [3.03, 6.00], lw=0.55, color="#d7dfe4", zorder=0)
            ax.text(tick, 2.73, str(tick), va="center", ha="center")
        side(2.73, "Lap time (s)")
        side(5.72, "At 6 seconds")
        side(3.72, "Driven path")
        ax.barh(5.72, 1, left=reject, color=pale, height=0.49)
        ax.barh(
            5.72,
            stop - reject - 1,
            left=reject + 1,
            facecolor="white",
            edgecolor=slate,
            height=0.49,
            linewidth=0.7,
            hatch="///",
        )
        ax.plot(stop, 5.72, "x", mew=1.5, ms=7, color=ink)
        ax.text(reject + 0.5, 6.26, "Action", ha="center", fontsize=8.3)
        ax.text((stop + reject + 1) / 2, 6.26, "Forecast", ha="center", fontsize=8.3)
        ax.text(stop + 0.29, 5.72, f"All 129 miss at {stop:.3f} s", va="center", ha="left", fontsize=8.5)
        for d in path:
            x = d["a"] / 1000
            if d["index"] >= 0:
                ax.barh(
                    3.72,
                    1,
                    left=x,
                    color=ink if d["long_count"] else pale,
                    height=0.49,
                    edgecolor="white",
                    linewidth=0.75,
                )
        ax.plot([crossing, crossing], [3.40, 4.30], color=slate, lw=0.9)
        ax.plot(crossing, 3.72, "D", mfc="white", mec=ink, ms=5)
        ax.text(crossing, 4.53, f"Checkpoint 1 at {crossing:.3f} s", va="center", ha="center", weight="bold")
        ax.plot([end, next_stop], [3.72, 3.72], color=slate, lw=0.82)
        ax.plot(next_stop, 3.72, "x", mew=1.4, ms=6, color=ink)
        ax.text(next_stop, 4.53, f"Forecast miss at {next_stop:.3f} s", ha="right", va="center")
        ax.plot([4, 16], [2.24, 2.24], color=slate, lw=0.65)
        for y, name in ((1.81, "Long"), (1.11, "Short"), (0.39, "Chosen")):
            side(y, name)
        for d in path:
            left = d["a"] / 1000
            for y, k in ((1.81, "long_count"), (1.11, "short_count")):
                ax.add_patch(
                    Rectangle((left + 0.024, y - 0.323), 0.952, 0.646, facecolor=light if d[k] else "#d5e0e6", lw=0)
                )
                ax.text(left + 0.5, y, str(d[k]), ha="center", va="center", weight="bold" if d[k] < 129 else "normal")
            method = "L" if d["long_count"] else "S" if d["short_count"] else "–"
            ax.add_patch(
                Rectangle(
                    (left + 0.024, 0.066),
                    0.952,
                    0.646,
                    facecolor=ink if method == "L" else pale if method == "S" else "white",
                    lw=0,
                )
            )
            ax.text(
                left + 0.5,
                0.39,
                method,
                ha="center",
                va="center",
                weight="bold",
                color="white" if method == "L" else ink,
            )
        fig.canvas.draw()
        for t in ax.texts:
            ext = t.get_window_extent(fig.canvas.get_renderer())
            require(
                0 <= ext.x0 <= ext.x1 <= fig.bbox.x1 and 0 <= ext.y0 <= ext.y1 <= fig.bbox.y1, "label beyond bounds"
            )
        buf = io.BytesIO()
        fig.savefig(buf, format="pdf", metadata={"Creator": "Matplotlib", "CreationDate": None, "ModDate": None})
        if preview:
            preview.mkdir(exist_ok=True, parents=True)
            fig.savefig(preview / "replanned-crossing.png", dpi=186)
        plt.close(fig)
    if write:
        PLOT.write_bytes(buf.getvalue())
    if write or not preview:
        require(PLOT.read_bytes() == buf.getvalue(), "changed crossing plot")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--preview", type=Path)
    args = p.parse_args()
    draw(verify(), write=args.write, preview=args.preview)
