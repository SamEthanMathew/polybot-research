"""Regenerate the full-grid and one-commitment scoring reports from reduced ledgers."""

import argparse
from collections import Counter

import acg_factorial_audit as first
import acg_pruning_extended_audit as audit
from acg_report_io import (
    DOC,
    OUT,
    TEX,
    actions,
    csv_text,
    emit,
    json_text,
    label,
    md_table,
    name,
    pattern,
    read,
    require,
    sha,
    tex_table,
)

GRID = "pruning-factorial-16m"
PANEL = "short-panel"
STAGES = ("deadline", "first_empty", "later_empty", "limit", "finish")
ARM = {"own": "Own", "exchange": "Borrowed"}
SCORE = {"original": "Long", "short": "Short"}
GUARD = {"legacy": "On", "disabled": "Off"}
END = {"limit": "L", "no_candidate": "E", "finish": "F", "budget": "C"}


def factorial(write=False):
    original, larger = first.verify(), audit.verify_16m()
    path1, path2 = OUT / "pruning-factorial/factorial.json", OUT / GRID / "results.json"
    old, new = read(path1), read(path2)
    records = []
    table = []
    for left, right in zip(old["jobs"], new["jobs"], strict=True):
        require(left["job"] == right["job"], "factorial order changed")
        a, b = left["row"], right["row"]
        require(a["path"][0]["finite"] == b["path"][0]["finite"], "first pool mismatch")
        base = (
            label(b["track"]),
            b["receiver"].title(),
            SCORE[b["policy"]],
            GUARD[b["cutoff"]],
            b["path"][0]["finite"],
        )
        table.append(
            (
                *base,
                actions(a),
                END[a["terminal"]],
                f"{a['ticks']:,}",
                actions(b),
                END[b["terminal"]],
                f"{b['ticks']:,}",
            )
        )
        for r in [a, b]:
            rec = {k: r[k] for k in (*first.FIELDS, "cap", "stream", "terminal", "finish_ms", "end_frame", "ticks")}
            rec.update(
                first_finite=r["path"][0]["finite"],
                actions=actions(r),
                decisions=len(r["path"]),
                draw_count_at_release=r["draws"],
                final_draw_count=r["path"][-1]["draws"],
                expired_at_horizon=sum(d["expired_at_horizon"] for d in r["path"]),
            )
            records.append(rec)
    msg = larger["totals"]
    headers = ["Track", "Prefix", "Score", "Cut", "Slots", "8M acts", "End", "Ticks", "16M acts", "End", "Ticks"]
    stages = {k: msg["stages"].get(k, 0) for k in END}
    require(len(records) == 32 and sum(stages.values()) == 16, "incomplete comparison")
    require(stages == {"limit": 8, "no_candidate": 8, "finish": 0, "budget": 0}, "inspect changed grid outcomes")
    require(larger["expired_at_horizon"] == 0, "inspect endpoint boundary")
    summary = {"8M": original, "16M": larger, "old_sha256": sha(path1), "new_sha256": sha(path2)}
    desc = f"""# The four selected checkpoint failures with two step limits

Every cell was run afresh at 16 million steps after two original runs were budget-censored.
The [local plan](protocol.md) superseded an [earlier unsealed proposal](draft-dec27.md).
Increasing the cap affects the work reservation check. It cannot extend the game's final
limit of T + 300 ms. These cases were selected after the original failures were known.

With the larger cap, the two previously censored runs reached the final time limit without
finishing. Both were long forecasts with the intermediate cutoffs disabled. Each reproduced
all 15 decisions observed at 8M before continuing. All 14 other cells reproduced every
recorded field except timing and the cap. The original two censors remain visible.

{md_table(headers, table, 4)}

Letters denote an empty pool (E), final limit (L), budget censor (C) or finish (F).
Slots count the first pool's finite entries, including duplicates. Acts count commitments.
Cut denotes the intermediate checkpoint cutoff. Long scores after the commitment and
up to three seconds of reference following. Short scores at the commitment endpoint.
The final time limit can shorten the action and the forecast. The step cap can prevent a decision from starting.

D1 is Desert 1 (seed 7, worker 0), S7 Summer 7 (8, 1), W3 Winter 3 (7, 0) and W5 Winter 5 (7, 2).
The [32 rows](../../../../results/research/acg-followup/{GRID}/grid.csv) also give final frames and stream
and decision counts for the [8M](../pruning-factorial/report.md) and
[16M](../../../../results/research/acg-followup/{GRID}/results.json)
runs. The [summary](../../../../results/research/acg-followup/{GRID}/summary.json) includes both charge totals.

All eight runs with cutoffs ended with an empty pool at 16M. All eight without them reached
the final time limit. The four long, cutoff-free paths agree with the recorded choices and
charges in the earlier full searches. No expiry landed on a scoring endpoint. There was
no successful output requiring a crossing audit. The repeated records do not establish
identity of unrecorded physical states or provide an independent sample.

The first grid used {original["metered_ticks"]:,} metered ticks and the second {msg["ticks"]:,}.
A tick is a physics step including reference construction, fixed playback, rollouts and
commitments. The totals omit earlier acquisition and verification, setup, overhead and
interrupted work. The 8M pause is documented in its report. The 16M coordinator was
interrupted after 10 completed jobs, leaving one attempt without an atomic result.
We saved the dispatch record, verified the completed rows and inputs, and repeated
that same Winter 3 attempt under the existing seal. No new cases were substituted.
"""
    files = {
        OUT / GRID / "summary.json": json_text(summary),
        OUT / GRID / "grid.csv": csv_text(records),
        DOC / GRID / "report.md": desc,
        TEX / "two-caps.tex": tex_table(
            "llllrrcrrcr",
            ["Track", "Prefix", "Score", "Cut", "Slots", "Acts", "End", "8M ticks", "Acts", "End", "16M ticks"],
            table,
            True,
        ),
    }
    emit(files, write)
    return summary


def diagnostic_rows(stops, old, short):
    data = []
    for job, case in sorted(stops.items()):
        if not case["stops"]:
            continue
        (expiry,) = case["stops"]
        original = old[job + ("legacy",)]
        initial = case["initial"]
        delta = expiry["at"] - initial["at"]
        require(expiry["n"] == 129 and expiry["at"] == expiry["cutoff"] + 1, "unexpected original pool")
        require(original["path"][0]["steps"] == 129 * delta, "original step identity failed")
        require(len(original["path"]) == 1 and actions(original) == 0, "wrong initial miss")
        for cutoff in GUARD:
            row = short[job + (cutoff,)]
            path = row["path"]
            events = row["committed_crossings"]
            crossed = next((event["frame"] for event in events if event["cp"] == expiry["cp"]), None)
            m = actions(row)
            slots = row["final_pool"] or []
            matched = sum(
                (slot["frame"], slot["cp"], slot["deadline"]) == (expiry["at"], expiry["cp"], expiry["cutoff"])
                for slot in slots
            )
            expected = (row["end_frame"] - initial["at"]) == 1000 * m
            full = all(d["steps"] == 130000 and d["index"] >= 0 for d in path[:m])
            same = matched == len(slots) == 129
            applicable = full and expected and same and cutoff == "legacy"
            extra = row["ticks"] - original["ticks"]
            if applicable:
                require(len(path) == m + 1 and actions(row) == m and m == delta // 1000, "wrong commitment count")
                require(extra == m * 1000, "identical-deadline charge identity failed")
                require(path[-1]["steps"] == 129 * (delta - m * 1000), "last pool charge mismatch")
            data.append(
                dict(
                    track=job[0],
                    seed=job[1],
                    worker=job[2],
                    receiver=job[3],
                    cutoff=cutoff,
                    reason="forecast" if delta > 1000 else "proposal",
                    old_expiry_after_handoff_ms=delta,
                    original_cp=expiry["cp"],
                    original_deadline=expiry["cutoff"],
                    committed_crossing=crossed,
                    passed_by_deadline=crossed is not None and crossed <= expiry["cutoff"],
                    first_finite=path[0]["finite"],
                    new_actions=m,
                    stage=audit.stage(row),
                    finish_ms=row["finish_ms"],
                    committed_end=row["end_frame"],
                    final_pool_slots=len(slots),
                    same_expiry_slots=matched,
                    same_expiry_pool=same,
                    legacy_original_ticks=original["ticks"],
                    new_ticks=row["ticks"],
                    tick_difference=extra,
                    tick_identity_applicable=applicable,
                )
            )
    require(len(data) == 280, "incomplete forecast diagnostic")
    return data


def charges(data):
    out = {}
    for reason in ("forecast", "proposal"):
        group = [r for r in data if r["reason"] == reason and r["cutoff"] == "legacy"]
        checked = [r for r in group if r["tick_identity_applicable"]]
        out[reason] = dict(
            n=len(group),
            applicable=len(checked),
            original_total=sum(r["legacy_original_ticks"] for r in group),
            short_total=sum(r["new_ticks"] for r in group),
            identity_sum=sum(1000 * r["new_actions"] for r in checked),
            checked_difference=sum(r["tick_difference"] for r in checked),
            checked_original=sum(r["legacy_original_ticks"] for r in checked),
            checked_short=sum(r["new_ticks"] for r in checked),
            commitments={str(k): v for k, v in Counter(r["new_actions"] for r in group).items()},
            signed_exceptions=[
                {k: r[k] for k in ("track", "receiver", "seed", "worker", "stage", "tick_difference")}
                for r in group
                if not r["tick_identity_applicable"]
            ],
        )
    return out


def eight_cells(stats):
    rows = []
    for score, sc in SCORE.items():
        for mode, am in ARM.items():
            for guard, cut in GUARD.items():
                c = stats["conditions"][f"{score}_{mode}_{guard}"]
                n = c["n"]
                stages = [c["detailed_stages"].get(k, 0) for k in STAGES]
                require(sum(stages) == n, "unreported stage")
                rows.append([sc, am, cut, n, *stages, c["improved"], c["total_gain_ms"], f"{c['ticks']:,}"])
    return rows


def all_turns(stats):
    rows = []
    for key, v in stats["paired"].items():
        a, b = [tuple(k.split("_")) for k in key.split("__")]
        parts = [i for i in range(3) if a[i] != b[i]]
        require(len(parts) == 1, "non-matched comparison")
        legends = [SCORE, ARM, GUARD]
        title = " / ".join((x[a[i]] if a[i] == b[i] else f"{x[a[i]]} to {x[b[i]]}") for i, x in enumerate(legends))
        rows.append(
            [
                title,
                *[v["completion"][k] for k in ("both", "first_only", "second_only", "neither")],
                v["same_finish_times"],
                v["same_finished_inputs"],
            ]
        )
    require(len(rows) == 12, "wrong number of transitions")
    return rows


def panel(write=False):
    summary = audit.verify_panel()
    old, _, stops = audit.historical_panel()
    path = OUT / PANEL / "results.json"
    jobs = read(path)["jobs"]
    short = {tuple(j["job"]): j["row"] for j in jobs}
    data = diagnostic_rows(stops, old, short)
    counts = charges(data)
    summary.update(measured_cost=counts, panel_sha256=sha(path))
    overall = summary["overall"]
    table = eight_cells(overall)
    transitions = all_turns(overall)
    cost = counts["forecast"]
    focus = []
    for label1, reason in [("Forecast", "forecast"), ("Proposal", "proposal")]:
        for cutoff, cut in GUARD.items():
            sub = [r for r in data if r["reason"] == reason and r["cutoff"] == cutoff]
            n = len(sub)
            seen = sum(r["committed_crossing"] is not None for r in sub)
            ontime = sum(r["passed_by_deadline"] for r in sub)
            act = sum(r["new_actions"] > 0 for r in sub)
            same = sum(r["same_expiry_pool"] for r in sub)
            success = sum(r["finish_ms"] is not None for r in sub)
            empty = sum(r["stage"] in ("first_empty", "later_empty") for r in sub)
            limit = sum(r["stage"] == "limit" for r in sub)
            require(empty + limit + success == n, "inspect other exits in strata")
            focus.append([label1, cut, n, act, seen, ontime, empty, same, limit, success])
    by_track = []
    for track, stats in summary["by_track"].items():
        for record in eight_cells(stats):
            by_track.append([name(track), *record])
    headers = [
        "Score",
        "Window",
        "Cut",
        "N",
        "Early",
        "First",
        "Later",
        "Limit",
        "Finish",
        "Faster",
        "Gain (ms)",
        "Ticks",
    ]
    focus_header = ["Old miss", "Cut", "N", "Act", "Pass", "In time", "Empty", "Same", "Limit", "Finish"]
    turns_header = ["Comparison", "Both", "First only", "Second only", "Neither", "Same time", "Same tape"]
    bounds = summary["boundaries"]
    coverage = summary["verification"]
    report = f"""# Short scoring at every eight-second release

This exploratory study includes both directions of all 122 original double finishes.
For each of the 244 receiving prefixes, we ran four short-scoring conditions in fresh offline
processes, and compared them to 976 recorded long-scoring attempts. Only the 976 short
runs are new. Four selected failures had already been probed in the pilot. All four
reproduce the pilot's logged path. The [local design](protocol.md) fixed the cohort and
schedule. The sealed receiver order was Standard then Once within ascending track, seed
and worker, with borrowed before own and cutoff on before off.

## Did the car actually reach the threatened checkpoint?

Rows below follow the original 140 empty first pools through both short-scoring runs.
Proposal means expiry within the first proposed second, forecast means later expiry.
Act records at least one executed replanning action. Pass is an observed crossing of
the original pending checkpoint after control returns. In time requires crossing by its
original deadline. Empty counts any terminal empty pool. Same counts the subset whose
129 final slots all expired at the original tick, checkpoint and deadline. Columns
overlap. Empty, Limit and Finish partition each row.

{md_table(focus_header, focus, 2)}

The forecast group committed the following numbers of actions with short scoring and
cutoffs on, shown as actions (attempts) in the distribution {pattern(cost["commitments"])}.
The long and short variants respectively charged {cost["original_total"]:,} and
{cost["short_total"]:,} steps in that group. The [accounting check](accounting-note.md)
was added during acquisition. It applies to {cost["applicable"]} of the {cost["n"]} cases,
for which the difference of {cost["checked_difference"]:,} steps equals the number of
commitment ticks replayed. A common expiry time can follow directly from the fixed
crossing rule. It does not imply identical physical states or a proven impossibility.
A pool expiry is a projected miss. The executed car may already have stopped.

See [all 280 diagnostic rows](../../../../results/research/acg-followup/short-panel/diagnostic.csv)
for the original pending checkpoint, actual crossings and exceptions, and
[summary counts](../../../../results/research/acg-followup/short-panel/summary.json) for all distributions.
The [complete new ledger](../../../../results/research/acg-followup/short-panel/results.json)
retains every measured post-handoff checkpoint crossing, final slot and decision record.

## Completion, work and improvements

Long scores at the end of the one-second proposal and up to three seconds of reference
following. Short scores at the end of the proposal. A change in horizon thus also changes
ranking. Cut controls the next-pending-checkpoint timeouts, including during playback.
The finish cap remains T + 300 ms and each game checkpoint is mandatory. Early means
stopped during playback. First and Later distinguish empty candidate pools at the first
decision and after a commitment. Limit is an unfinished attempt at the final cap.
Faster counts verified improvements over the starting lap. Gain sums improvements
in milliseconds with a zero for every failure, tie and slower finish.

{md_table(headers, table, 3)}

## Paired transitions with exactly one setting changed

Both, First only, Second only and Neither refer to finishing. The last two columns
compare finish times and input hashes among the attempts that both finished.

{md_table(turns_header, transitions)}

## Tracks

{md_table(["Track", *headers], by_track, 4)}

## Verification and use of resources

Before starting a decision, the short planner reserved its full worst-case charge.
The eight-million-step cap exceeded the full-pass bound. These comparisons use different total work. Ticks
include building the reference, fixed playback, proposals and commitments. They omit
setup, generation of the two solutions, decoding and verification. Across all new runs
there were {coverage["acquisition_verifier_calls"]:,} immediate successful-output checks and
{coverage["additional_verifier_calls"]:,} fresh-process verifier calls. The corresponding replay
counts were {coverage["acquisition_replay_ticks"]:,} and {coverage["additional_replay_ticks"]:,} steps.
Internal game-verifier work is opaque. A timeout on a crossing step can evade the cutoff.
We checked the recorded crossings of successful laps separately against strict deadlines.
With cutoffs on/off the numbers of successful laps with a violation were
{bounds["legacy"]["finishes_with_violation"]}/{bounds["disabled"]["finishes_with_violation"]}.
Slots that expired exactly at the scoring endpoint numbered
{bounds["legacy"]["expired_at_endpoint"]}/{bounds["disabled"]["expired_at_endpoint"]}, of which
{bounds["legacy"]["finite_and_expired"]}/{bounds["disabled"]["finite_and_expired"]} received a finite score.

The 28 December coordinator interruption left 122 completed jobs and six attempts without
atomic records. We preserved the dispatch ledger, checked the files and seal, then repeated
only those incomplete jobs and continued the schedule. Totals exclude those partial attempts.
All inputs and simulation stayed offline. No automated runs were uploaded to the leaderboard.
"""
    files = {
        OUT / PANEL / "summary.json": json_text(summary),
        OUT / PANEL / "diagnostic.csv": csv_text(data),
        DOC / PANEL / "report.md": report,
        TEX / "panel.tex": tex_table(
            "lllrrrrrrrrr",
            ["Score", "Input", "Cut", "N", "Early", "First", "Later", "Limit", "Finish", "Wins", "ms", "Steps"],
            table,
            True,
        ),
        TEX / "forecast.tex": tex_table("llrrrrrrrr", focus_header, focus, True),
        TEX / "horizon-transitions.tex": tex_table("lrrrrrr", turns_header, transitions, True),
    }
    emit(files, write)
    return summary


def verify(write=False):
    return {GRID: factorial(write), PANEL: panel(write)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=["both", "factorial", "panel"], nargs="?", default="both")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.part in ("both", "factorial"):
        print("16M", factorial(args.write)["16M"]["totals"])
    if args.part in ("both", "panel"):
        print("Panel", panel(args.write)["totals"])
