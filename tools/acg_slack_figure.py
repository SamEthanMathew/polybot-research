"""Plot all 16 cases of the exploratory finish-allowance pilot."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "results/research/acg-followup/slack/pilot.json"
PLAN = ROOT / "docs/research/acg-followup/slack/figure-plan.md"
OUT = ROOT / "results/research/acg-followup/slack"
TRACKS = ("desert-1", "winter-5")
MODES = ("own", "exchange")
COLUMNS = ((300, 1), (300, 4), (2000, 1), (2000, 4))
STATUS = {"finish": 0, "limit": 1, "no_candidate": 2, "budget": 3}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def index_rows(document):
    rows = document["rows"]
    result = {}
    for row in rows:
        key = (row["track"], row["mode"], row["allowance"], row["width"])
        if key in result or row["terminal"] not in STATUS:
            raise ValueError("duplicate cell or unknown terminal status")
        if row["receiver"] != "standard" or row["h"] != 8000 or row["ticks"] > 16_000_000:
            raise ValueError("unexpected receiver, handoff or budget")
        if (row["terminal"] == "finish") != (row["finish_ms"] is not None and row["verified"] is True):
            raise ValueError("inconsistent finish status")
        result[key] = row
    expected = {(t, m, a, w) for t in TRACKS for m in MODES for a, w in COLUMNS}
    if set(result) != expected:
        raise ValueError("pilot must contain exactly its complete 16-cell schedule")
    return result


def render(rows, ext):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Patch

    colors = ["#b5d4c5", "#edc9a7", "#d9cce3", "#d8dadd"]
    labels = ["Finish", "Final limit", "No candidate", "Budget censor"]
    fig, axes = plt.subplots(2, 1, figsize=(9.6, 5.7))
    fig.subplots_adjust(left=0.17, right=0.97, top=0.82, bottom=0.23, hspace=0.55)
    for ax, track in zip(axes, TRACKS, strict=True):
        matrix = [[STATUS[rows[(track, mode, a, w)]["terminal"]] for a, w in COLUMNS] for mode in MODES]
        ax.imshow(matrix, cmap=ListedColormap(colors), vmin=-0.5, vmax=3.5, aspect="auto")
        for y, mode in enumerate(MODES):
            for x, (allowance, width) in enumerate(COLUMNS):
                row = rows[(track, mode, allowance, width)]
                status = labels[STATUS[row["terminal"]]]
                if row["terminal"] == "finish":
                    status += f" {row['finish_ms'] - row['base_ms']:+d} ms"
                text = f"{status}\n{row['ticks'] / 1_000_000:.2f}M ticks"
                ax.text(x, y, text, ha="center", va="center", fontsize=8)
        ax.set_xticks(range(4), ["+0.3 s\nwidth 1", "+0.3 s\nwidth 4", "+2 s\nwidth 1", "+2 s\nwidth 4"])
        ax.set_yticks(range(2), ["Own", "Borrowed"])
        ax.set_title(track.replace("-", " ").title(), loc="left", fontsize=10, weight="bold")
        ax.set_xticks(np.arange(-0.5, 4, 1), minor=True)
        ax.set_yticks(np.arange(-0.5, 2, 1), minor=True)
        ax.grid(which="minor", color="white", linewidth=2)
        ax.tick_params(which="both", length=0)
    fig.suptitle("Exploratory finish-allowance and recovery pilot", x=0.17, ha="left", fontsize=12, weight="bold")
    fig.legend(
        [Patch(facecolor=c) for c in colors],
        labels,
        loc="lower center",
        ncol=4,
        frameon=False,
        fontsize=8,
        bbox_to_anchor=(0.53, 0.105),
    )
    fig.text(0.17, 0.035, "Two selected cases; no independent-trial inference. Verification work is extra.", fontsize=8)
    buf = io.BytesIO()
    metadata = (
        {"Title": "Exploratory finish-allowance pilot", "CreationDate": None, "ModDate": None}
        if ext == "pdf"
        else {"Software": "Matplotlib"}
    )
    fig.savefig(buf, format=ext, dpi=160, metadata=metadata)
    plt.close(fig)
    return buf.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    rows = index_rows(json.loads(DATA.read_text()))
    import matplotlib

    summary = {
        "status": "exploratory; two selected cases; not a statistical test",
        "cells": len(rows),
        "input_sha256": digest(DATA),
        "plan_sha256": digest(PLAN),
        "script_sha256": digest(Path(__file__)),
        "matplotlib_version": matplotlib.__version__,
    }
    outputs = {
        "pilot-grid.pdf": render(rows, "pdf"),
        "pilot-grid.png": render(rows, "png"),
        "figure-summary.json": (json.dumps(summary, indent=2, sort_keys=True) + "\n").encode(),
    }
    for name, content in outputs.items():
        path = OUT / name
        if args.write:
            path.write_bytes(content)
        elif path.read_bytes() != content:
            raise ValueError(f"stale output: {name}")
    print("Wrote" if args.write else "Reproduced", "the complete 16-cell pilot figure.")


if __name__ == "__main__":
    main()
