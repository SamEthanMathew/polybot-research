"""Summarize every completed fixed factorial arm without treating censors as failures."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results/research/acg-followup/pruning-factorial"
DOC = ROOT / "docs/research/acg-followup/pruning-factorial/report.md"


def main():
    result = json.loads((OUT / "factorial.json").read_text())
    assert result["completed"] and len(result["jobs"]) == 16
    assert all(x["status"] == "completed" for x in result["jobs"])
    entries = result["jobs"]
    labels = ["Original + legacy", "Short + legacy", "Original + disabled", "Short + disabled"]
    colors = ["#777777", "#a3a3a3", "#3266a8", "#8cb5e0"]
    fig, ax = plt.subplots(figsize=(9, 4.7))
    for i, entry in enumerate(entries):
        row = entry["row"]
        case = i // 4
        treatment = i % 4
        actions = sum(p["index"] >= 0 for p in row["path"])
        ax.bar(
            case * 5 + treatment,
            actions,
            color=colors[treatment],
            edgecolor="black",
            linewidth=0.5,
            hatch="//" if row["terminal"] == "budget" else None,
        )
        ax.text(
            case * 5 + treatment,
            actions + 0.12,
            {"no_candidate": "N", "limit": "L", "finish": "F", "budget": "C"}[row["terminal"]],
            ha="center",
            fontsize=8,
        )
    ax.set_xticks(
        [1.5, 6.5, 11.5, 16.5], ["Desert 1\nOnce", "Summer 7\nStandard", "Winter 3\nOnce", "Winter 5\nStandard"]
    )
    ax.set_ylabel("Committed replanning actions")
    ax.set_ylim(bottom=0)
    from matplotlib.patches import Patch

    ax.legend(
        handles=[Patch(facecolor=c, edgecolor="black", label=name) for c, name in zip(colors, labels, strict=True)],
        fontsize=8,
        ncol=2,
    )
    ax.set_title("Adaptive four-case cutoff × scoring-horizon follow-up")
    fig.text(
        0.5,
        0.01,
        "N = empty pool    L = time limit    F = finish    C (hatched) = budget censor    •    Four selected cases",
        ha="center",
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    fig.savefig(OUT / "factorial.png", dpi=180)
    fig.savefig(OUT / "factorial.pdf", metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)
    rows = []
    for entry in entries:
        r = entry["row"]
        path = r["path"]
        first = path[0]["finite"] if path else "not observed"
        actions = sum(p["index"] >= 0 for p in path)
        rows.append(
            f"| {r['track']} / {r['receiver']} ({r['seed']},{r['worker']}) | {r['policy']} | {r['cutoff']} |"
            f" {first} | {actions} | {r['terminal']} | {r['end_frame']:,} | {r['ticks']:,} |"
        )
    counts = {k: sum(e["row"]["terminal"] == k for e in entries) for k in ("finish", "no_candidate", "limit", "budget")}
    legacy = sum(e["comparison"].get("pilot_complete_non_timing_match", False) for e in entries)
    deadline = [e for e in entries if e["job"][-2:] == ["original", "disabled"]]
    full = sum(e["comparison"].get("historical_complete_match") is True for e in deadline)
    prefix = sum(e["comparison"].get("historical_decision_prefix_match") is True for e in deadline)
    assert counts["finish"] == 0
    assert all(not e.get("verification") for e in entries)
    text = (
        """# Adaptive four-case pruning and checkpoint-cutoff follow-up

This exploratory 2 × 2 follow-up reuses four deliberately selected prior failure cases. Its schedule was
fixed locally after the prior pilot and historical cutoff results were known. Every arm is shown below.
Original and short policies differ in score endpoint as well as horizon. A within-horizon comparison
changes the cutoff. The disabled-cutoff arms retain mandatory game checkpoints and the T+300 ms finish
cap. Legacy cutoff polling retains its one-tick crossing ambiguity.

![All arms with censors hatched](../../../../results/research/acg-followup/pruning-factorial/factorial.png)

[Vector figure](../../../../results/research/acg-followup/pruning-factorial/factorial.pdf)
[Complete reduced ledger](../../../../results/research/acg-followup/pruning-factorial/factorial.json)
[Locally sealed protocol](protocol.md)

| Case | Scoring policy | Cutoff | First finite slots | Committed actions | Stop | Final frame | Metered steps |
|---|---|---|---:|---:|---|---:|---:|
"""
        + "\n".join(rows)
        + f"""

Across the 16 scheduled arms there were {counts["finish"]} observed finishes, {counts["no_candidate"]}
empty pools, {counts["limit"]} finish-time-limit stops, and {counts["budget"]} budget censors. Both
budget-censored observations remain unresolved in this run. Finite counts refer to candidate slots,
which may contain duplicate actions. The 8-million-step cap includes reference construction, fixed
playback, candidate rollouts and committed actions. Conservative reservation can censor before the cap
is consumed. Actual total work differs by policy. Replay, game verification and other overhead fall
outside the meter.

All {legacy} legacy cells reproduced the pilot's recorded fields other than timing. The four
original+disabled cells matched {prefix} historical decision prefixes, including {full} complete
recorded paths. These same-engine checks cannot establish equality of unrecorded physics states. No arm
returned a finished recording for a separate verifier or strict crossing check.

The 27 December pause left nine completed rows and an interrupted short-horizon legacy run on Winter 3
with no completed outcome. We preserved the pause ledger, verified those nine rows, and repeated the
interrupted attempt before completing the schedule on 28 December. See the [independent
checks](independent-review.md). Step totals exclude the partial attempt.

The result describes these four outcome-selected cases and the particular implementations. It cannot
estimate generalization or show a pure horizon effect, a physically impossible recovery, or superiority
over retaining an incumbent. The manifest is a local commitment. All computation was offline. No
automated leaderboard runs were uploaded.
"""
    )
    DOC.write_text(text)
    print("Wrote report and figures")


if __name__ == "__main__":
    main()
