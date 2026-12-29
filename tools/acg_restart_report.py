"""Look up and check restart policies under the fixed per-track budget."""

from __future__ import annotations

import argparse

import acg_restart_results as study
from acg_report_io import DOC, TEX, csv_text, emit, json_text, label, md_table, require, tex_table

NAMES = {
    "early": "Playback stop",
    "first_action": "Action",
    "first_prediction": "Forecast",
    "later_empty": "Later empty",
    "limit": "Final limit",
    "finish": "Finish",
}


def millions(n):
    return f"{n / 1e6:.2f}"


def tables(s):
    all_cases = s["overall"]
    nominal = all_cases["policy"]
    streams, conditions, stages, waves, sensitivity = [], [], [], [], []
    for key, c in all_cases["streams"].items():
        p = c["paired"]
        streams.append(
            [
                key,
                c["acted"],
                c["finishes"],
                p["both"],
                p["first_only"],
                p["second_only"],
                p["neither"],
                c["improvements"]["T"]["count"],
                c["improvements"]["T"]["gain_ms"],
                millions(c["charged"]),
            ]
        )
    for stage in study.STAGES:
        c = all_cases["stages"][stage]
        stages.append(
            [
                NAMES[stage],
                c["n"],
                c["new_actions"],
                c["fresh_finish_any"],
                c["policy_tried"],
                c["retries"],
                c["policy_rescued"],
                c["policy_finish"],
                c["missed"],
            ]
        )
    for wave, w in nominal["waves"].items():
        waves.append(
            [
                wave,
                w["considered"],
                w["admitted"],
                w["skipped"],
                w["finishes"],
                w["beat_T"],
                w["gain_ms"],
                millions(w["charge"]),
                millions(w["remaining"]),
            ]
        )
    for t, cell in [*s["tracks"].items(), ("total", all_cases)]:
        track = label(t) if t != "total" else "All"
        p = cell["policy"]
        off = cell["comparator"]
        conditions.append(
            [
                track,
                cell["n"],
                off["finishes"],
                p["finishes"],
                cell["ceiling"],
                p["calls"] - cell["n"],
                millions(p["budget"]),
                millions(off["spent"]),
                millions(p["spent"]),
                millions(p["unused"]),
            ]
        )
        d = cell["sensitivity"]
        if t == "total":
            lohi = d["independent_visit_extremes"]
            swaps = list(d["same_stream_order"].values())
            raw = d["pass_only_finishes"]
        else:
            lohi = d["visit_range"]["finishes"]
            swaps = [r["finishes"] for r in d["stream_orders"].values()]
            raw = d["pass_only"]["guarded"]["finishes"]
        sensitivity.append(
            [
                track,
                p["finishes"],
                lohi["low"],
                lohi["high"],
                min(swaps),
                max(swaps),
                raw,
                millions(off["unused"]),
                millions(cell["unguarded_minimum_reserve"]) if t != "total" else "--",
            ]
        )
    return dict(
        budget=(["Round", "Left", "Run", "Skip", "Fin", "Wins", "Gain", "Cost", "Unspent"], waves),
        streams=(["Round", "Act", "Fin", "Both", "New", "Lost", "Neither", "Wins", "Gain", "Cost"], streams),
        stages=(["Initial state", "N", "Act", "Any", "Tried", "Calls", "Added", "Fin", "Missed"], stages),
        tracks=(["Track", "N", "First", "Retry", "Any", "Calls", "Cap", "Off", "On", "Unused"], conditions),
        sensitivity=(["Track", "Fin", "Low", "High", "Min", "Max", "Pass", "Unused", "Reserve"], sensitivity),
    )


def prose(s, t):
    all_cases = s["overall"]
    policy, comp = all_cases["policy"], all_cases["comparator"]
    hist = all_cases["finish_frequency"]
    steps = policy["spent"]
    pilot = all_cases["streams"]["0"]
    placements = all_cases["sensitivity"]
    total_cost = sum(c["all_steps"] for c in s["acquisition"].values())
    increments = policy["improvements"]
    rounds = sorted(placements["same_stream_order"].values())
    gains = md_table(
        ["Reference", "One pass wins", "One pass ms", "With retries wins", "With retries ms"],
        [
            [
                name,
                pilot["improvements"][k]["count"],
                pilot["improvements"][k]["gain_ms"],
                increments[k]["count"],
                increments[k]["gain_ms"],
            ]
            for k, name in (("T", "Starting lap"), ("receiver", "Receiving solution"), ("best", "Fastest of all three"))
        ],
    )
    return f"""# Reinvesting simulation steps in another attempt

[Fixed plan](protocol.md) · [Independent checks](independent-review.md)

In this offline batch the cutoff policy with restarts completed {policy["finishes"]} of
244 assignments. Each single-pass policy had completed {comp["finishes"]}. The difference
of {all_cases["paired"]["first_only"]} comes from {all_cases["distinct_rescued_pairs"]} prior pairs and
{all_cases["distinct_rescued_prefixes"]} distinct receiving prefixes within layout.
The policy stops retrying after a verified finish. It preserves prior successes by design.

The original budget intervention was selected after seeing the large relative step
saving for eight borrowed seconds. All runs are on the same 122 selected pairs, two
receiving directions per pair. We allocate work within a track. Results say nothing
about moving steps between players in a live race. Another policy could budget
across tracks, keep a snapshot, admit a partial call or decide to give up earlier.

## Allocation

{md_table(*t["tracks"])}

First is the count from either original single pass. Retry counts assignments
finished under the allocation rule. Any counts those ever finished under four
guarded streams, ignoring affordability. Calls counts added passes actually admitted.
Cap gives a track's simulator budget in millions of steps. Off and On give the
charges for the allocation with cutoffs disabled and enabled. Unused here means
the remainder for the guarded policy.

{md_table(*t["budget"])}

At each round, Left is the number considered. No retry is offered to a finish or
a playback exit. The next columns count admitted passes and skips for insufficient
reserve. Fin, Wins and Gain count new finishes, new improvements on T and summed
positive gain in ms. The last two columns give cost and pooled remaining steps
in millions, summing across the separate layout budgets.

At the start of each round we visit ascending seed and worker, then Standard
receiver before Once. Admission reserves a complete worst-case pass from zero
including direct replays. The reserve covers all 129 rollouts and each commitment
through T + 300 ms. Release unused steps and continue after skipping a job.
The original unguarded first round did not leave a full reserve for any
unsolved job in its layout. Comparing only the single guarded and unguarded
original jobs yields no change in the 23 finish times or input digests.
The three new streams were executed only with cutoffs enabled.

## Sensitivity to the search stream

{md_table(*t["streams"])}

Each row is a separate guarded pass for every assignment. Both, New, Lost and
Neither compare to round 0. Act counts assignments with a new commitment.
Cost covers the entire round, including cases the policy would skip. Of
244 assignments, {hist["0"]} succeeded in none of the four trials, {hist["1"]}
in one, {hist["2"]} in two, {hist["3"]} in three and {hist["4"]} in all four.
These are repeated measurements on the same cases.

{md_table(*t["stages"])}

Initial state groups by the guarded round 0 outcome. Action and Forecast are
first empty pools separated by the time of expiry relative to the one-second
commitment. Act counts assignments with at least one commitment in any of the
three fresh streams and Any those with at least one finish in those streams.
Tried counts cases granted a retry. Calls counts admitted retries. Added counts
assignments rescued and Fin counts final assignments finished. Missed counts
unresolved jobs with an untried successful branch. Of the 158 cases screened
out by [original lag](../transitions/screen.md), {all_cases["lag"]["possible"]}
finished under at least one stream, and {all_cases["lag"]["rescued"]} under the
budgeted procedure. No screen was applied to the policy.

{gains}

Keep only the first verified finish. Earlier solutions and the starting lap
may require restarting if actual inputs have changed. Credit only positive
time savings, with zero for failures. There is no credit for repeated wins
on the same assignment.

## What would changing the order do?

{md_table(*t["sensitivity"])}

Low and High give the sensitivity range over the cyclic rotations of the forward
and reverse receiver lists. The total gives the sum of independent minima or
maxima within each track. Min and Max vary the order of the three fresh streams.
The total uses one of six common stream orders across tracks. This range is
{rounds[0]} to {rounds[-1]} finishes. Pass counts finishes excluding verification
from costs and reserves. Unused here is the unguarded remaining budget. Reserve
is the smallest reserve for an unguarded failure on that track. A personal cap of
one full reserve could never admit another full reserve after positive spending.

We charged {steps:,} steps including {steps - policy["pass_steps"]:,} direct replay
steps to the guarded allocation and {comp["spent"]:,} to the unguarded allocation.
Direct checks cost T + 3F for a finish at F. For the historical unguarded pass
these are standardized charges based on the same verified outputs. It did not
rerun in this experiment. Actual collection of all 976 guarded passes, including
round 0 repeats and additional branches outside the allocator, used
{total_cost:,} measured and direct replay steps. Separate CPU, elapsed time and
game-verifier call counts are in the summary. Stock checks, internal verifier work,
input acquisition and original solution generation are outside this budget.
There is no measured wall-time guarantee.

[Assignments](../../../../results/research/acg-followup/restarts/assignments.csv) ·
[Decisions and balances](../../../../results/research/acg-followup/restarts/allocations.csv) ·
[Exact summaries, timing and order checks](../../../../results/research/acg-followup/restarts/summary.json)
"""


def files(s, rows, logs):
    t = tables(s)
    out = {
        study.FOLDER / "summary.json": json_text(s),
        study.FOLDER / "assignments.csv": csv_text(rows),
        study.FOLDER / "allocations.csv": csv_text(logs),
        DOC / "restarts/report.md": prose(s, t),
    }
    for key, (headers, items) in t.items():
        out[TEX / ("restarts-" + key + ".tex")] = tex_table("l" + "r" * (len(headers) - 1), headers, items, True)
    return out


def verify(write=False, require_stock=True):
    import acg_restart_audit as review

    independent = review.verify(require_stock=require_stock)
    x, rows, logs = study.calculate()
    for key in ("sha256", "acquisition", "overall", "tracks"):
        require(independent[key] == x[key], "independent restart analysis disagrees on " + key)
    ordered = {}
    for entry in logs:
        if entry["rule"] == "guarded" and entry["admitted"]:
            k = tuple(entry[name] for name in ("track", "seed", "worker", "receiver"))
            ordered.setdefault(k, []).append(entry["index"])
    selected = []
    for r in rows:
        k = tuple(r[name] for name in ("track", "seed", "worker", "receiver"))
        selected.append(dict(job=list(k), rounds=ordered[k], finish_ms=r["policy_finish_ms"]))
    require(independent["selected"] == selected, "independent per-handoff restart decisions")
    emit(files(x, rows, logs), write)
    return x


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--write", action="store_true")
    arg.add_argument("--before-stock", action="store_true")
    opt = arg.parse_args()
    s = verify(opt.write, not opt.before_stock)
    print("Assigned", s["overall"]["n"], "paired with no cutoffs", s["overall"]["paired"])
    print("Guarded completions by stream", [x["finishes"] for x in s["overall"]["streams"].values()])
