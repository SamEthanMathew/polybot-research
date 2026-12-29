"""Render all four selected pruning cases without dropping negative outcomes."""

import argparse
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "results/research/acg-followup/pruning/pilot.json"
OUT = ROOT / "results/research/acg-followup/pruning"


def draw(document, ext):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    assert document["completed"] and len(document["jobs"]) == 8
    rows = [e["row"] for e in document["jobs"] if e["status"] == "completed"]
    assert len(rows) == 8 and all(r["terminal"] == "no_candidate" for r in rows)
    keys = sorted({(r["track"], r["seed"], r["worker"], r["receiver"]) for r in rows})
    assert len(keys) == 4
    fig, ax = plt.subplots(figsize=(9, 4.6))
    fig.subplots_adjust(left=0.26, right=0.96, top=0.82, bottom=0.30)
    ys = list(range(4))
    for key, y in zip(keys, ys, strict=True):
        group = [r for r in rows if (r["track"], r["seed"], r["worker"], r["receiver"]) == key]
        for offset, policy, color in ((-0.18, "original", "#739aae"), (0.18, "short", "#e3a65f")):
            r = next(x for x in group if x["policy"] == policy)
            count = sum(x["index"] >= 0 for x in r["path"])
            ax.barh(y + offset, count, height=0.31, color=color)
            ax.text(count + 0.045, y + offset, str(count), va="center", fontsize=9)
    ax.set_yticks(ys, [f"{k[0]} / {k[3]}" for k in keys])
    ax.invert_yaxis()
    ax.set_xlim(0, 4)
    ax.set_xticks(range(5))
    ax.set_xlabel("Committed actions before the planner found no candidate")
    ax.set_title("Targeted post-hoc pruning pilot: all 8 runs failed to finish", loc="left", fontsize=10, weight="bold")
    ax.legend(
        ["Original: 3 s extra lookahead", "Alternative: 1 s commitment horizon"],
        loc="lower center",
        bbox_to_anchor=(0.50, -0.40),
        ncol=2,
        frameon=False,
        fontsize=8,
    )
    fig.text(
        0.26,
        0.035,
        "Four selected earlier failures; horizons and scores both differ. No population inference.",
        fontsize=8,
    )
    ax.spines[["top", "right"]].set_visible(False)
    buf = io.BytesIO()
    metadata = (
        {"Title": "Exploratory continuation-pruning pilot", "CreationDate": None, "ModDate": None}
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
    document = json.loads(DATA.read_text())
    outputs = {"pilot.pdf": draw(document, "pdf"), "pilot.png": draw(document, "png")}
    for name, content in outputs.items():
        path = OUT / name
        if args.write:
            path.write_bytes(content)
        else:
            assert path.read_bytes() == content, f"stale figure: {name}"
    print(
        ("Wrote" if args.write else "Reproduced"),
        "complete pruning figure; input SHA-256",
        hashlib.sha256(DATA.read_bytes()).hexdigest(),
    )


if __name__ == "__main__":
    main()
