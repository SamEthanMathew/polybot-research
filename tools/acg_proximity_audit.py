"""Reproduce the post-hoc, same-donor proximity sensitivity from reduced data."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import platform
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "results/research/acg-exchange"
DEST = ROOT / "results/research/acg-followup/proximity"
TRACKS = ("desert-1", "summer-5", "summer-7", "winter-3", "winter-5")
KEY = ("track", "seed", "worker", "donor", "seconds")
PAIR = ("track", "seed", "worker")
THRESHOLDS = ((2.0, 30.0), (0.25, 5.0), (0.10, 5.0))
FILES = ("paired_separation.csv", "donor_pairs.csv", "reference_locks.csv")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def unique(rows: list[dict[str, str]], fields: tuple[str, ...]) -> dict[tuple[str, ...], dict[str, str]]:
    result = {}
    for row in rows:
        key = tuple(row[field] for field in fields)
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = row
    return result


def join(separations, outcomes, references, expected=244):
    """Pair each exchanged state with the donor under its identical playback."""
    separation_index = unique([r for r in separations if r["seconds"] == "3"], KEY)
    outcome_index = unique([r for r in outcomes if r["seconds"] == "3"], KEY)
    reference_index = unique([r for r in references if r["seconds"] == "3"], PAIR)
    if set(separation_index) != set(outcome_index) or len(outcome_index) != expected:
        raise ValueError("missing, extra or unmatched three-second comparison")
    joined = []
    for key in sorted(outcome_index):
        case = outcome_index[key]
        measurement = separation_index[key]
        pair = tuple(case[field] for field in PAIR)
        if pair not in reference_index:
            raise ValueError(f"missing reference comparison for {pair!r}")
        if case["track"] not in TRACKS or {case["receiver"], case["donor"]} != {"standard", "once"}:
            raise ValueError("invalid track, receiver or donor")
        distance = float(measurement["separation_m"])
        heading = float(measurement["heading_deg"])
        if not math.isfinite(distance) or not math.isfinite(heading) or distance < 0 or not 0 <= heading <= 180:
            raise ValueError("invalid separation or heading")
        if case["donor_finish"] not in ("0", "1") or case["other_finish"] not in ("0", "1"):
            raise ValueError("invalid finish outcome")
        near = distance <= 2.0 and heading <= 30.0
        if case["proximity"] != ("near" if near else "outside") or measurement["close"] != str(int(near)):
            raise ValueError("proximity classification mismatch")
        match = reference_index[pair][case["donor"] + "_matches"]
        if match not in ("0", "1"):
            raise ValueError("invalid reference match")
        joined.append(
            dict(
                key=key,
                pair=pair,
                track=case["track"],
                donor=case["donor"],
                distance=distance,
                heading=heading,
                donor_finish=int(case["donor_finish"]),
                other_finish=int(case["other_finish"]),
                reference_matches=int(match),
            )
        )
    return joined


def summarize(rows, max_distance, max_heading):
    selected = [r for r in rows if r["distance"] <= max_distance and r["heading"] <= max_heading]

    def count(group):
        outcomes = Counter((r["donor_finish"], r["other_finish"]) for r in group)
        return {
            "cases": len(group),
            "pairs": len({r["pair"] for r in group}),
            "both": outcomes[1, 1],
            "donor_only": outcomes[1, 0],
            "other_only": outcomes[0, 1],
            "neither": outcomes[0, 0],
            "standard_donors": sum(r["donor"] == "standard" for r in group),
            "once_donors": sum(r["donor"] == "once" for r in group),
            "reference_matching": sum(r["reference_matches"] for r in group),
        }

    result = count(selected)
    result["distance_m_le"] = max_distance
    result["heading_degrees_le"] = max_heading
    result["by_track"] = {track: count([r for r in selected if r["track"] == track]) for track in TRACKS}
    result["by_donor"] = {donor: count([r for r in selected if r["donor"] == donor]) for donor in ("standard", "once")}
    return result


def render_chart(summaries, ext):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    names = ("Both finish", "Donor prefix only", "Other prefix only", "Neither")
    columns = ("both", "donor_only", "other_only", "neither")
    colors = ("#54819a", "#df8f45", "#6a527f", "#b8bdc1")
    fig, ax = plt.subplots(figsize=(10.4, 4.5))
    fig.subplots_adjust(left=0.22, right=0.76, top=0.84, bottom=0.30)
    for y, row in enumerate(summaries):
        left = 0.0
        for col, color in zip(columns, colors, strict=True):
            value = row[col]
            width = 100 * value / row["cases"] if row["cases"] else 0
            ax.barh(y, width, left=left, color=color, height=0.55, edgecolor="white", linewidth=0.6)
            if width >= 6:
                ax.text(left + width / 2, y, str(value), ha="center", va="center", fontsize=9, color="black")
            left += width
        counts = " / ".join(str(row[col]) for col in columns)
        ax.text(102, y, counts, va="center", fontsize=8, clip_on=False)
    ax.set_yticks(range(len(summaries)))
    ax.set_yticklabels(
        [f"≤{r['distance_m_le']:g} m and ≤{r['heading_degrees_le']:g}°\n(n={r['cases']})" for r in summaries]
    )
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("Share of selected comparisons (%)")
    ax.set_title("Same donor controls for three seconds, then replanning", loc="left", fontsize=11, weight="bold")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in colors]
    fig.legend(handles, names, ncol=4, fontsize=8, frameon=False, loc="lower center", bbox_to_anchor=(0.51, 0.10))
    fig.text(0.78, 0.86, "Counts: both / donor / other / neither", fontsize=7)
    fig.text(
        0.22,
        0.025,
        "Exploratory, nested subsets; labels are counts, not independent trials.",
        fontsize=8,
    )
    ax.spines[["top", "right"]].set_visible(False)
    buf = io.BytesIO()
    metadata = (
        {"Title": "Exploratory same-donor proximity sensitivity", "CreationDate": None, "ModDate": None}
        if ext == "pdf"
        else {"Software": "Matplotlib"}
    )
    fig.savefig(buf, format=ext, dpi=160, metadata=metadata)
    plt.close(fig)
    return buf.getvalue()


def calculate(source=SOURCE):
    import matplotlib

    inputs = {name: read_csv(source / name) for name in FILES}
    rows = join(inputs[FILES[0]], inputs[FILES[1]], inputs[FILES[2]])
    summaries = [summarize(rows, *threshold) for threshold in THRESHOLDS]
    baseline = summaries[0]
    if tuple(baseline[k] for k in ("cases", "both", "donor_only", "other_only", "neither")) != (216, 126, 64, 11, 15):
        raise ValueError("the previously reported proximity table did not reproduce")
    return {
        "status": "post-hoc exploratory; nested dependent subsets; no new simulations",
        "comparison": "three-second identical donor playback, then matched-stream replanning",
        "total_directed_cases": len(rows),
        "analysis_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "protocol_sha256": hashlib.sha256(
            (ROOT / "docs/research/acg-followup/proximity/PROTOCOL.md").read_bytes()
        ).hexdigest(),
        "python_version": platform.python_version(),
        "matplotlib_version": matplotlib.__version__,
        "source_sha256": {name: hashlib.sha256((source / name).read_bytes()).hexdigest() for name in FILES},
        "thresholds": summaries,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    report = calculate()
    outputs = {
        "summary.json": (json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n").encode(),
        "proximity.pdf": render_chart(report["thresholds"], "pdf"),
        "proximity.png": render_chart(report["thresholds"], "png"),
    }
    if args.write:
        DEST.mkdir(parents=True, exist_ok=True)
        for name, data in outputs.items():
            (DEST / name).write_bytes(data)
            print("Wrote", DEST.relative_to(ROOT) / name)
    else:
        for name, data in outputs.items():
            if not (DEST / name).is_file() or (DEST / name).read_bytes() != data:
                raise SystemExit(f"Missing or stale output: {name}")
        print("Reproduced all proximity audit outputs.")


if __name__ == "__main__":
    main()
