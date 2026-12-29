"""Render all eight cells of the exploratory crossed-reference pilot."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "results/research/acg-followup/crossref/pilot.json"
AUDIT = ROOT / "results/research/acg-followup/crossref/audit.json"
PLAN = ROOT / "docs/research/acg-followup/crossref/figure-plan.md"
OUT = ROOT / "results/research/acg-followup/crossref"
CASES = (("standard", "own"), ("standard", "exchange"), ("once", "own"), ("once", "exchange"))
REFS = ("original", "once")
STATUS = {"finish": 0, "limit": 1, "no_candidate": 2, "deadline": 3, "budget": 4}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows_from_inputs():
    pilot = json.loads(DATA.read_text())
    audit = json.loads(AUDIT.read_text())
    if not pilot["completed"] or audit["pilot_sha256"] != sha(DATA) or audit["case_count"] != 4:
        raise ValueError("pilot is incomplete or differs from its audit")
    if [(c["receiver"], c["mode"]) for c in pilot["cases"]] != list(CASES):
        raise ValueError("unexpected fixed handoff schedule")
    rows = []
    for case in pilot["cases"]:
        if case["track"] != "winter-1" or case["h"] != 3000 or case["base_ms"] != 16977:
            raise ValueError("unexpected handoff or reference")
        if [a["reference"] for a in case["arms"]] != list(REFS):
            raise ValueError("reference arm schedule differs")
        for arm in case["arms"]:
            if arm["terminal"] not in STATUS or arm["ticks"] > arm["budget"] or arm["budget"] != 8_000_000:
                raise ValueError("invalid terminal or budget")
            finish = arm["finish_ms"]
            if (finish is not None) != (arm["terminal"] == "finish"):
                raise ValueError("inconsistent finish")
            if finish is not None and (
                not arm["fresh_process_verified"] or arm["strict_checkpoint_audit"]["strict_violations"]
            ):
                raise ValueError("finish lacks a clean fresh replay")
            rows.append(
                {
                    "receiver": case["receiver"],
                    "mode": case["mode"],
                    "reference": arm["reference"],
                    "terminal": arm["terminal"],
                    "ticks": arm["ticks"],
                    "finish_offset_ms": None if finish is None else finish - case["base_ms"],
                }
            )
    return rows


def render(rows, ext):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Patch

    colors = ["#b5d4c5", "#edc9a7", "#d9cce3", "#f1dba9", "#d8dadd"]
    names = ["Finish", "Final limit", "No candidate", "Pre-handoff deadline", "Budget censor"]
    index = {(r["receiver"], r["mode"], r["reference"]): r for r in rows}
    fig, ax = plt.subplots(figsize=(8.4, 5.7))
    fig.subplots_adjust(left=0.26, right=0.96, top=0.83, bottom=0.25)
    matrix = [[STATUS[index[r, m, ref]["terminal"]] for ref in REFS] for r, m in CASES]
    ax.imshow(matrix, cmap=ListedColormap(colors), vmin=-0.5, vmax=4.5, aspect="auto")
    for y, (receiver, mode) in enumerate(CASES):
        for x, ref in enumerate(REFS):
            row = index[receiver, mode, ref]
            text = names[STATUS[row["terminal"]]]
            if row["finish_offset_ms"] is not None:
                text += f" {row['finish_offset_ms']:+d} ms"
            ax.text(x, y, f"{text}\n{row['ticks'] / 1_000_000:.2f}M ticks", ha="center", va="center", fontsize=8)
    ax.set_xticks(range(2), ["Original source", "Completed Once"])
    ax.xaxis.tick_top()
    ax.set_yticks(range(4), ["Standard / own", "Standard / borrowed", "Once / own", "Once / borrowed"])
    ax.set_xticks(np.arange(-0.5, 2, 1), minor=True)
    ax.set_yticks(np.arange(-0.5, 4, 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=2)
    ax.tick_params(which="both", length=0)
    fig.suptitle("One selected pair: changing the planner reference", x=0.26, ha="left", fontsize=11, weight="bold")
    fig.legend(
        [Patch(facecolor=c) for c in colors[:3]],
        names[:3],
        loc="lower center",
        ncol=3,
        frameon=False,
        fontsize=8,
        bbox_to_anchor=(0.58, 0.13),
    )
    fig.text(
        0.26,
        0.05,
        "Exploratory; references are known complete trajectories. Verification and acquisition are extra.",
        fontsize=7.5,
    )
    buf = io.BytesIO()
    metadata = (
        {"Title": "Exploratory crossed-reference pilot", "CreationDate": None, "ModDate": None}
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
    rows = rows_from_inputs()
    import matplotlib

    summary = {
        "status": "post-hoc display; one selected pair; not independent confirmation",
        "cases": 4,
        "arms": len(rows),
        "pilot_sha256": sha(DATA),
        "audit_sha256": sha(AUDIT),
        "plan_sha256": sha(PLAN),
        "script_sha256": sha(Path(__file__)),
        "matplotlib_version": matplotlib.__version__,
    }
    outputs = {
        "reference-grid.pdf": render(rows, "pdf"),
        "reference-grid.png": render(rows, "png"),
        "figure-summary.json": (json.dumps(summary, indent=2, sort_keys=True) + "\n").encode(),
    }
    for name, content in outputs.items():
        path = OUT / name
        if args.write:
            path.write_bytes(content)
        elif path.read_bytes() != content:
            raise ValueError(f"stale output: {name}")
    print("Wrote" if args.write else "Reproduced", "the complete crossed-reference grid.")


if __name__ == "__main__":
    main()
