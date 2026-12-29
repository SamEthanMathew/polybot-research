"""Generate the selective-fallback diagnostic from both phase ledgers."""

import argparse
from collections import Counter
from itertools import product

import acg_fallback_audit as check
from acg_report_io import (
    DOC,
    HISTORY,
    OUT,
    TEX,
    actions,
    csv_text,
    emit,
    gains,
    json_text,
    label,
    md_table,
    read,
    require,
    sha,
    tex_table,
)

DIR = OUT / "fallback"
GROUPS = [
    ("All", "all"),
    ("First", "first"),
    ("Within action", "within_action"),
    ("In prediction", "prediction"),
    ("Later", "later"),
    ("Own 3 s", "own_3000"),
    ("Borrowed 3 s", "exchange_3000"),
    ("Own 8 s", "own_8000"),
    ("Borrowed 8 s", "exchange_8000"),
    ("Standard", "standard"),
    ("Once", "once"),
    *[(label(t), t) for t in check.REFERENCE],
]
CELLS = [
    ("Own 3 s", "own_3000"),
    ("Borrowed 3 s", "exchange_3000"),
    ("Own 8 s", "own_8000"),
    ("Borrowed 8 s", "exchange_8000"),
    ("All", "total"),
]
POLICIES = [("Original", "ordinary"), ("Fallback", "fallback"), ("No cutoff", "no_cutoff")]


def coordinates(cp, limits, times, prefix):
    value = times.get(cp)
    deadline = limits[cp] if cp is not None else None
    state = "no_choice" if cp is None else "unvisited" if value is None else "on_time" if value <= deadline else "late"
    return {prefix + "_" + k: v for k, v in dict(cp=cp, deadline=deadline, crossing=value, status=state).items()}


def files_per_trial(summary):
    old = {
        check.key(r): r
        for r in read(HISTORY / "release.json")["rows"]
        if not r["control"] and r["h"] in (3000, 8000) and r["terminal"] == "no_candidate"
    }
    entries = read(DIR / "empty/results.json")["jobs"]
    require(len(entries) == len(old) == 281, "incorrect schedule")
    events, trials = [], []
    for e in entries:
        row = e["row"]
        key = tuple(e["job"])
        baseline = old[key]
        i = len(baseline["path"]) - 1
        tail = row["path"][i:]
        limits = row["checkpoint_limits"]
        times = {q["cp"]: q["frame"] for q in row["committed_crossings"]}
        treatment = ("within_action" if tail[0]["short_count"] == 0 else "prediction") if i == 0 else "later"
        ids = {f: row[f] for f in check.FIELDS}
        stage = [z for z in tail if z["ordinary_index"] < 0]
        for j, d in enumerate(stage, 1):
            slot = d["slots"][d["index"]] if d["index"] >= 0 else None
            predicted = slot["cp"] if slot else None
            require(d["long_count"] == 0 and (slot is None) == (d["short_count"] == 0), "nonempty trigger")
            eligible = {s["representative"] for s in d["slots"] if s["score_at_commitment"] is not None}
            event = dict(
                **ids,
                treatment=treatment,
                event=j,
                a=d["a"],
                winner=d["index"],
                planned=d["distinct_planned_segments"],
                eligible_slots=d["short_count"],
                eligible=len(eligible),
                projected_stop=slot["frame"] if slot else None,
                cp_at_decision=d["cp_start"],
                projected_checkpoint_count=len({s["cp"] for s in d["slots"]}),
                **coordinates(d["cp_start"] if slot else None, limits, times, "initial"),
                **coordinates(predicted, limits, times, "predicted"),
                terminal=row["terminal"],
                finish_ms=row["finish_ms"],
            )
            events.append(event)
        extra = row["ticks"] - baseline["ticks"]
        require(
            extra == row["end_frame"] - baseline["end_frame"] + sum(d["pool_steps"] for d in tail[1:]),
            "new work includes a second simulation of the original empty pool",
        )
        regular = next((d["a"] for d in tail if d["ordinary_index"] >= 0), None)
        trials.append(
            dict(
                **ids,
                treatment=treatment,
                first_empty=baseline["end_frame"],
                first_new_index=tail[0]["index"],
                first_regular_again=regular,
                additional_actions=actions(row) - actions(baseline),
                fallback_actions=sum(d["index"] >= 0 for d in stage),
                terminal=row["terminal"],
                finish_ms=row["finish_ms"],
                gain_ms=gains(row),
                ticks=row["ticks"],
                extra_ticks=extra,
            )
        )
    totals = summary["original_empty_groups"]["all"]
    require(sum(r["extra_ticks"] for r in trials) == totals["extra_ticks"], "extra charge")
    require(sum(r["first_regular_again"] is not None for r in trials) == totals["returned_to_long"], "return count")
    require(len(events) == totals["empty_pools"], "missing empty pools")
    for when, cp in product(("first", "all"), ("initial", "predicted")):
        n = Counter(r[cp + "_status"] for r in events if when == "all" or r["event"] == 1)
        for state in ("on_time", "late", "unvisited"):
            require(n[state] == totals[f"{when}_{cp}_{state}"], "inconsistent crossing rates")
    summary["new_action_distribution"] = {
        k: dict(sorted(Counter(r["additional_actions"] for r in trials if r["treatment"] == k).items()))
        for k in ("within_action", "prediction", "later")
    }
    summary["different_threatened_checkpoint"] = sum(r["initial_cp"] != r["predicted_cp"] for r in events)
    summary["returns_by_threat"] = dict(
        Counter(
            r["predicted_status"]
            for r in events
            if r["event"] == 1
            and tuple(r[k] for k in check.FIELDS)
            in {tuple(q[k] for k in check.FIELDS) for q in trials if q["first_regular_again"] is not None}
        )
    )
    return trials, events


def tables(summary):
    groups = summary["original_empty_groups"]
    main, checkpoint, performance = [], [], []
    for name, k in GROUPS:
        a = groups[k]
        main.append(
            [
                name,
                a["cases"],
                a["obtained_action"],
                a["returned_to_long"],
                a["additional_actions"],
                a["terminal_no_candidate"],
                a["terminal_limit"],
                a["terminal_finish"],
                a["retained_ms"],
                f"{a['extra_ticks'] / 1e6:.2f}",
            ]
        )
    for name, k in GROUPS[:5]:
        a = groups[k]
        for which in ("first", "all"):
            count = a["obtained_action" if which == "first" else "fallback_commitments"]
            values = [
                a[f"{which}_{cp}_{v}"] for cp in ("initial", "predicted") for v in ("on_time", "late", "unvisited")
            ]
            require(sum(values[:3]) == sum(values[3:]) == count, "wrong event denominators")
            checkpoint.append([name, which.title(), count, *values])
    for title, k in CELLS:
        seq = [summary["policies"][key][k] for _, key in POLICIES]
        performance.append(
            [title, seq[0]["attempts"], *[e["finishes"] for e in seq], *[f"{e['ticks'] / 1e9:.4f}" for e in seq]]
        )
    return {
        "fallback": (
            "lrrrrrrrrr",
            ["Group", "Cases", "Act", "Long", "Moves", "Empty", "Limit", "Finish", "Gain", "Extra"],
            main,
        ),
        "fallback-crossings": (
            "llrrrrrrr",
            ["Group", "Choice", "N", "Timely", "Late", "Absent", "Timely", "Late", "Absent"],
            checkpoint,
        ),
        "fallback-cost": (
            "lrrrrrrr",
            ["Playback", "Cases", "Original", "Fallback", "Off", "Original", "Fallback", "Off"],
            performance,
        ),
    }


def report(summary, items):
    a = summary["original_empty_groups"]["all"]
    costs = summary["actual"]
    checks = summary["checks"]
    short = summary["first_short_transitions"]

    def table(key, n=1):
        _, heading, rows = items[key]
        return md_table(heading, rows, n)

    return f"""# Selective scoring after the original pool empties

The [policy and schedules](protocol.md) were fixed locally after the original recovery and pilot results were known.
The planner kept any ordinary winner. If all 129 long scores were unavailable, it took the best finite
commitment score on those same rollouts, if one existed. Ordinary scoring had priority again at the next decision.

## All previously empty pools

Across 281 previous stops, the fallback added **{a["terminal_finish"]} finishes** by T + 300 ms.
The original and cutoff-free algorithms had zero finishes in these same cases. The fallback gave at least one
additional action in {a["obtained_action"]} cases, as expected from the archived expiry records.
An ordinary pool subsequently had a finite choice in {a["returned_to_long"]} of these cases.
The [Summer 5 timeline](../manuscript/figures/replanned-crossing.pdf) shows how a new decision
led to a timely crossing after every forecast had predicted a miss. That attempt later stopped
at a different checkpoint. These measurements cannot establish physical impossibility.

{table("fallback")}

The first five rows describe all 281 stops, the 140 initial stops, the two strata of initial stops,
and the 141 later stops. Subsequent rows partition the 281 separately by assignment and duration, receiving
arm and track. Act counts cases with a new action. Long counts cases with a later finite ordinary pool.
Moves sums all additional actions. Empty, Limit and Finish partition every case. Gain sums positive
improvements over the starting lap in ms, assigning zero on failure. Extra is additional work in millions
of simulation steps, including actions and subsequent pools. The original empty pool is charged only once.

## Did the threat materialise?

{table("fallback-crossings", 2)}

First uses one chosen fallback per original stop that obtained a new action. All counts every new fallback
choice. N is the number of such choices. The first triple describes the checkpoint pending at the choice.
The second describes the checkpoint at the predicted stop of the chosen candidate. Timely means crossed
by the deadline. Late means crossed afterwards. Absent means unvisited before the pass stopped. These are
observations on the committed car. The two checkpoint indices differ in
{summary["different_threatened_checkpoint"]} of {a["fallback_commitments"]} choices. A single pass can
contribute several choices about the same checkpoint. We found {checks["late_playback_crossings"]} late
crossings during fixed playback and {checks["late_committed_crossings"]} during replanning across all
306 newly executed passes.

In the 281 original empty pools, {a["first_eligible_slots"]:,} of {281 * 129:,} slots had a commitment
score. They represent {a["first_eligible_actions"]:,} distinct planned segments out of
{a["first_planned_actions"]:,}, summing within-pool counts. Across {a["empty_pools"]:,} empty pools
including subsequent ones, {a["multiple_predicted_checkpoints"]:,} pools had more than one predicted
checkpoint. Duplicate planned inputs need not yield the same forecast if one is the unedited slot.
See [all empty decisions](../../../../results/research/acg-followup/fallback/events.csv) and
[case outcomes](../../../../results/research/acg-followup/fallback/trials.csv).

On the 140 first failures, short scoring at every decision and fallback scoring both finished in
{short["both"]} cases. Short scoring alone finished in {short["short_only"]}, selective fallback
alone in {short["fallback_only"]} and neither in {short["neither"]}. The first choices under these
two policies use the same short scores. Later choices can differ.

## Reconstructing a policy comparison

{table("fallback-cost")}

The first three policy columns count finishes. The last three give billions of measured steps.
Off disables intermediate cutoffs. Original and Off are the original two runs per condition.
The fallback column combines 306 fresh executions and 670 unchanged archived finish or final-limit rows.
Of the 306 executions, six ended during playback and 19 were reproduction checks (13 finishes and
six final limits). Winter 3 had no matching finish or final-limit control after eight borrowed seconds.
Each case occurs once in these combined counts.

The fresh executions cost {costs["ticks"]:,} steps compared with 858,468,795 for their original counterparts.
The increment was {a["extra_ticks"]:,} steps. Adding these scores within an original rollout also costs
bookkeeping. No conclusion about elapsed-time speedups follows. The preservation argument applies under
deterministic replay, matched streams and a nonbinding cap. It would not justify carrying these outcomes
forward under a shared binding budget. Separate verification charged {checks["verification_replay_ticks"]:,}
replay steps and made {checks["verifier_calls"]} opaque game-verifier calls before the stock worker check.

See the [numerical summary](../../../../results/research/acg-followup/fallback/summary.json) and
[independent assessment](independent-review.md). The five tracks and 122 generating pairs are unchanged.
"""


def verify(write=False):
    summary = check.verify()
    require(summary["short_checked"], "finish the short panel before finalising the fallback report")
    trials, events = files_per_trial(summary)
    summary["sources"] = {
        s: sha(OUT / s / "results.json") for s in ("short-panel", "fallback/empty", "fallback/controls")
    }
    items = tables(summary)
    files = {
        DIR / "summary.json": json_text(summary),
        DIR / "trials.csv": csv_text(trials),
        DIR / "events.csv": csv_text(events),
        DOC / "fallback/report.md": report(summary, items),
    }
    for name, (align, header, rows) in items.items():
        files[TEX / (name + ".tex")] = tex_table(align, header, rows, True)
    emit(files, write)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    summary = verify(parser.parse_args().write)
    print(summary["policies"]["fallback"]["total"])
