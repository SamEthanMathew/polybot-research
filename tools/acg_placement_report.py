"""Analyze fixed eight-second release with early or late four-second substitutions."""

import argparse
import csv
from collections import Counter, defaultdict
from itertools import product
from statistics import mean

import acg_placement_audit as check
from acg_pair_outcomes import describe, paired
from acg_pruning_extended_audit import ARMS
from acg_report_io import (
    DOC,
    HISTORY,
    OUT,
    TEX,
    csv_text,
    emit,
    gains,
    json_text,
    md_table,
    name,
    read,
    require,
    sha,
    tex_table,
)

ORDERS = check.ORDERS
DIR = OUT / "placement"
STAGES = ("deadline", "first_empty", "later_empty", "limit", "playback_finish", "finish")
ORIGINAL_TIMES = "818d1e49f85f9242dea179d2033f1eb897d96ec4518cea0814a1314c34fa8648"


def saved():
    path = HISTORY / "late_cases.csv"
    require(sha(path) == ORIGINAL_TIMES, "changed receiver timing record")
    with path.open(newline="") as handle:
        res = {
            (r["track"], int(r["seed"]), int(r["worker"]), r["receiver"]): (int(r["T"]), int(r["own_ms"]))
            for r in csv.DictReader(handle)
            if r["stage"] == "opening"
        }
    require(len(res) == 244, "missing original timing")
    return res


def receiver_data(history, switches):
    rows = history | switches
    times = saved()
    cases = []
    equivalent = 0
    fields = (
        "prefix_ticks",
        "lock_sha256",
        "release",
        "path",
        "terminal",
        "ticks",
        "finish_ms",
        "end_frame",
        "draws",
        "input_sha256",
        "verified",
    )
    for key, (source, own) in sorted(times.items()):
        rival = (*key[:3], check.partner(key[3]))
        require(times[rival][0] == source, "different references")
        benchmark = min(source, own, times[rival][1])
        a, b = switches[key + ("OB",)], switches[key + ("BO",)]
        delta = a["between_tape_changes"]
        require(delta == b["between_tape_changes"], "block count changed")
        rec = dict(
            track=key[0],
            seed=key[1],
            worker=key[2],
            receiver=key[3],
            cut=a["b"],
            T=source,
            prior_ms=own,
            best_prior_ms=benchmark,
            early_changes=delta[0],
            late_changes=delta[1],
        )
        by_hash = {}
        for arm in ORDERS:
            r = rows[key + (arm,)]
            require(r["base_ms"] == source and r["b"] == a["b"], "inconsistent times")
            require(r["prefix_sha256"] == a["prefix_sha256"], "different prefix")
            digest = r["lock_sha256"]
            if digest in by_hash:
                require(all(by_hash[digest][f] == r[f] for f in fields), "different results from identical full inputs")
                equivalent += 1
            by_hash[digest] = r
            t = r["finish_ms"]
            rec.update(
                {
                    f"{arm}_stage": check.stage(r),
                    f"{arm}_finish_ms": t,
                    f"{arm}_steps": r["ticks"],
                    f"{arm}_gain_ms": gains(r),
                    f"{arm}_beat_own": int(t is not None and t < own),
                    f"{arm}_beat_prior": int(t is not None and t < benchmark),
                }
            )
            if arm in ("OB", "BO"):
                rec[f"{arm}_actual_changed"] = r["actual_changed_ticks"]
                rec[f"{arm}_actual_borrowed"] = r["actual_borrowed_ticks"]
                rec[f"{arm}_matches_reference"] = int(all(r["block_matches_source"]))
        rec["outcomes"] = "".join(str(check.completed(rows[key + (order,)])) for order in ORDERS)
        cases.append(rec)
    require(len(cases) == 244, "missing outcomes")
    return cases, equivalent


def contrasts(data):
    patterns = Counter(x["outcomes"] for x in data)
    pairs = {(x["track"], x["seed"], x["worker"]): {} for x in data}
    results = {}
    for x in data:
        pairs[x["track"], x["seed"], x["worker"]][x["receiver"]] = dict(
            zip(ORDERS, map(int, x["outcomes"]), strict=True)
        )
    require(len(pairs) == 122 and all(set(p) == set(ARMS) for p in pairs.values()), "incomplete pairs")
    quads = [tuple(p[r][a] for a in ("OB", "BO") for r in ARMS) for p in pairs.values()]
    balance = describe(quads)
    by_order = {a: [p[r][a] for p in pairs.values() for r in ARMS] for a in ORDERS}
    for b, a in (("BO", "OO"), ("BB", "OB"), ("OB", "OO"), ("BB", "BO"), ("OB", "BO"), ("BB", "OO")):
        margins = paired(zip(by_order[b], by_order[a], strict=True))
        results[b + "-" + a] = margins | dict(
            difference_pp=100 * (margins["first_only"] - margins["second_only"]) / len(data)
        )
    delta = results["BB-OB"]["difference_pp"] - results["BO-OO"]["difference_pp"]
    check_delta = results["BB-BO"]["difference_pp"] - results["OB-OO"]["difference_pp"]
    require(abs(delta - check_delta) < 1e-10, "inconsistent additive interaction")
    return dict(
        matched=balance,
        one_block=results,
        interaction_pp=delta,
        patterns={"".join(k): patterns["".join(k)] for k in product("01", repeat=4)},
    )


def post_hoc(history, switches):
    """Group by the two pre-existing tick counts and by repeated Standard prefix."""
    rows = history | switches
    by_prefix = defaultdict(list)
    groups = {"More late": [], "Same count": [], "More early": []}
    for key in sorted({job[:4] for job in switches}):
        early, late = switches[key + ("OB",)]["between_tape_changes"]
        groups["More late" if late > early else "Same count" if early == late else "More early"].append(key)
        anchor = history[key[:3] + ("standard", "OO")]
        by_prefix[key[0], anchor["b"], anchor["prefix_sha256"]].append(key)
    require(len(by_prefix) == 7 and sum(map(len, by_prefix.values())) == 244, "unexpected prefix grouping")
    for bucket in (*by_prefix.values(), *groups.values()):
        counts = Counter(k[:3] for k in bucket)
        require(all(v == 2 for v in counts.values()), "incomplete pairs in sensitivity group")
    effect = [check.contrast(bucket, rows) for bucket in by_prefix.values()]
    return dict(
        standard_prefixes=effect,
        standard_input_sequences=len({d for _, _, d in by_prefix}),
        equal_prefix_pp=mean(r["OB_minus_BO_pp"] for r in effect),
        input_counts={label: check.describe(bucket, rows) for label, bucket in groups.items()},
    )


def outcome_table(stats):
    rows = []
    for order in ORDERS:
        c = stats["overall"]["conditions"][order]
        stages = c["detailed_stages"]
        require(sum(stages.get(k, 0) for k in STAGES) == c["n"] == 244, "unreported terminal stage")
        rows.append([order, *[stages.get(k, 0) for k in STAGES], c["improved"], c["total_gain_ms"], f"{c['ticks']:,}"])
    return rows


def placement_row(kind, stats):
    values = [stats["conditions"][a]["stages"].get("finish", 0) for a in ORDERS]
    d = stats["OB_minus_BO_pp"]
    counts = [stats["paired"][k] for k in ("both", "OB_only", "BO_only", "neither")]
    require(sum(counts) == stats["n"], "missing placement cases")
    require(values[1] == counts[0] + counts[1] and values[2] == counts[0] + counts[2], "inconsistent margins")
    return [kind, stats["n"], *values, *counts, f"{d:+.1f}" if d is not None else "---"]


def program_tables(stats, cases):
    r = stats["overall"]
    sec = stats["additional"]
    main = [placement_row(name(t), d) for t, d in stats["by_track"].items()]
    main.extend(placement_row(arm.title(), d) for arm, d in stats["by_receiver"].items())
    main.append(placement_row("All", r))
    main.extend(placement_row(label, group) for label, group in stats["post_hoc"]["input_counts"].items())
    primary = ["Group", "N", "OO", "OB", "BO", "BB", "Both", "OB only", "BO only", "Neither", "Gap"]
    performance = ["Order", "Early", "First", "Later", "Limit", "In play", "In search", "Wins", "ms", "Steps"]
    offer = [[a, sum(v[a + "_beat_own"] for v in cases), sum(v[a + "_beat_prior"] for v in cases)] for a in ORDERS]
    counts = [(k, v) for k, v in sec["patterns"].items()]
    outcome_patterns = [[*counts[i], *counts[i + 4], *counts[i + 8], *counts[i + 12]] for i in range(4)]
    exposure = []
    for arm in ("BO", "OB"):
        st = r["conditions"][arm]
        b, c = st["borrowed"], st["changed"]
        exposure.append(
            [
                arm,
                b["full"],
                f"{b['ticks']:,}",
                b["minimum"],
                b["median"],
                c["unchanged"],
                c["median"],
                f"{c['ticks']:,}",
                sum(v[arm + "_matches_reference"] for v in cases),
            ]
        )
    dts = [
        [k, v["both"], v["first_only"], v["second_only"], v["neither"], f"{v['difference_pp']:+.1f}"]
        for k, v in sec["one_block"].items()
    ]
    return dict(
        primary=(primary, main),
        performance=(performance, outcome_table(stats)),
        faster=(["Order", "Beats own", "Beats best prior"], offer),
        patterns=(["Pattern", "N"] * 4, outcome_patterns),
        exposure=(
            ["Order", "Full", "Ticks", "Min", "Median", "Unchanged", "Median changed", "Changes", "Source"],
            exposure,
        ),
        contrasts=(["Contrast", "Both", "First only", "Second only", "Neither", "Gap"], dts),
    )


def report(stats, tables):
    t = {k: md_table(*v) for k, v in tables.items()}
    r = stats["overall"]
    cross = stats["supplementary_fixed_window_pairs"]["paired"]
    by = stats["additional"]["matched"]
    early, late = [stats["planned_key_changes"][arm] for arm in ("early", "late")]
    leave = stats["leave_out_pp"]
    pre = stats["controls"]["work"]
    post = stats["switches"]["work"]
    v = stats["switches"]["verification"]
    return f"""# Moving four borrowed seconds within a fixed eight-second window

All comparisons were scheduled for release at b + 8 s with the same reference, stream,
checkpoint schedule and finish limit. O means the receiver's controls, B the other car's,
at the original ticks. Each letter covers four seconds. OB borrows late, BO early.
We ran 488 new mixed windows on the 244 original receiving prefixes and used their 488
archived OO and BB controls. Before running any mixed window, 20 historical checks
reproduced the recorded paths, charges, outcomes and handoff measures.

## Does placement matter under the same scheduled time to search?

The main OB minus BO difference was {r["OB_minus_BO_pp"]:+.2f} percentage points.
Tracks weighted equally gave {stats["equal_track_pp"]:+.2f} points.
Omitting any one track gave {min(leave.values()):+.2f} to {max(leave.values()):+.2f}.
Each row gives counts, with a gap in percentage points. The last four counts partition
the same receivers by whether OB and BO finished. Each of the {r["n"]} receivers
had at least one different control tick in each block. We added the last three groups
after seeing the results. They compare the number of changed ticks in the two blocks.
A tick counts once if any key differs. They regroup the same assignments.
A further post-hoc check gave equal weight to the seven track-specific Standard
prefix groups, retaining both receivers in every pair. It gave {stats["post_hoc"]["equal_prefix_pp"]:+.2f} points.
The groups use track, tick and input digest. Ignoring track leaves
{stats["post_hoc"]["standard_input_sequences"]} different Standard control sequences.

{t["primary"]}

The [secondary contrasts](additional-comparisons.md) also hold the planned tape fixed
and interchange prefixes. Under this regrouping {cross["both"]} finished in both conditions,
{cross["OB_only"]} only in OB, {cross["BO_only"]} only in BO and {cross["neither"]} in neither.
Both groupings have the same marginal rates. Summing the two directions in each of the
122 pairs, OB finished more often in
{by["pairs_first_better"]} pairs and BO in {by["pairs_second_better"]}. There were
{by["count_difference"]["0"]} ties. These are dependent contrasts on the same pairs.

## What actually changed?

Planned controls differed on a median of {early["median"]:g} ticks in the early block and
{late["median"]:g} ticks in the late block across 122 pairs. The respective ranges
were {early["minimum"]} to {early["maximum"]} and {late["minimum"]} to {late["maximum"]}.
The two mixed tapes within a pair each occur in both assignments. A deadline can
still truncate actual playback. An identical-block control is preserved wherever
present. We verified {stats["equivalent_assignments"]} redundant assignments with identical
planned window and prefix against an earlier cell in the same set of four.

Full counts receivers who executed all 4,000 borrowed ticks. The following three
columns give total, minimum and median borrowed ticks. The next three summarize
executed ticks differing from the original receiver controls. Source counts planned
windows identical to the original starting lap.

{t["exposure"]}

## Finishing, time gain and work

Early is a playback deadline stop. First and Later are empty pools. Limit is a final
timeout. In play covers finishes up to and including the planned release. In search counts later finishes.
Wins count faster laps than T. The ms column sums retained gains with zeros for
slower laps, ties and failures. Steps include reference, playback, proposals and
commitment physics. A finish may escape the legacy rule if a checkpoint is crossed
on the first late tick. We checked successful recordings separately for this.

{t["performance"]}

If the offline researcher can keep an earlier lap before the intervention, improving
the receiver's known solution and improving the fastest of T and both solutions give
the following counts. An earlier lap may be incompatible once new inputs are executed.

{t["faster"]}

## Joint outcomes

Each bit is a finish in order OO, OB, BO, BB.

{t["patterns"]}

One-block changes, with the double change and placement contrast for reference.
Each row holds the receiver fixed. Gaps are percentage points for first minus second.

{t["contrasts"]}

On the observed finish-rate scale the interaction BB − OB − BO + OO was
{stats["additional"]["interaction_pp"]:+.2f} percentage points. This arithmetic contrast
does not isolate a physical effect. The controls, road segment and intermediate states
change with placement. The early and late blocks can differ in the number of changed
keys although the schedule assigns exactly four seconds to each.

## Checks

The 20 repeated controls used {pre["ticks"]:,} metered steps and the 488 mixed windows
used {post["ticks"]:,}, excluding generation, verification and overhead. All
{v["additional_verifier_calls"]} new mixed-window finishes were verified twice in the same
engine, once in a fresh process. The extra verification replay used
{v["additional_replay_ticks"]:,} steps. The game verifier's own cost is opaque. We did
not independently validate every rejected rollout. Controls add no cases. All 244
receivers were kept even when the car stopped before release. No population sampling
or equal-work advantage is assumed.

The [protocol](protocol.md), [independent checks](independent-review.md),
[per-receiver data](../../../../results/research/acg-followup/placement/receivers.csv) and
[summary](../../../../results/research/acg-followup/placement/summary.json) document the
study. It used the offline worker only.
"""


def verify(write=False):
    stats = check.verify()
    history = check.inputs()[0]
    full = read(DIR / "switches/results.json")
    switches = {tuple(e["job"]): e["row"] for e in full["jobs"]}
    cases, equivalent = receiver_data(history, switches)
    extra = contrasts(cases)
    r = stats["overall"]
    require(extra["matched"]["difference_pp"] == r["OB_minus_BO_pp"], "placement effect mismatch")
    fixed = stats["supplementary_fixed_window_pairs"]
    for k, stats_by in (("same_receiver", r), ("same_window", fixed)):
        counts = stats_by["paired"]
        expected = dict(
            both=counts["both"], neither=counts["neither"], first_only=counts["OB_only"], second_only=counts["BO_only"]
        )
        require(extra["matched"][k] == expected, "rearrangement changed paired outcomes")
    require(all(v == r["patterns_OO_OB_BO_BB"].get(k, 0) for k, v in extra["patterns"].items()), "pattern mismatch")
    require(
        sum(x["OB_actual_borrowed"] for x in cases) == r["conditions"]["OB"]["borrowed"]["ticks"], "mismatched exposure"
    )
    stats.update(
        additional=extra,
        post_hoc=post_hoc(history, switches),
        equivalent_assignments=equivalent,
        input_sha256={p: sha(DIR / p / "results.json") for p in check.PHASES},
    )
    require(stats["sensitivity"]["both_differ"]["n"] == r["n"], "identical blocks require separate reporting")
    tables = program_tables(stats, cases)
    files = {
        DOC / "placement/report.md": report(stats, tables),
        DIR / "summary.json": json_text(stats),
        DIR / "receivers.csv": csv_text(cases),
        TEX / "placement.tex": tex_table("lrrrrrrrrrr", *tables["primary"], True),
        TEX / "placement-stages.tex": tex_table("lrrrrrrrrr", *tables["performance"], True),
        TEX / "placement-patterns.tex": tex_table("lrlrlrlr", *tables["patterns"], True),
        TEX / "placement-contrasts.tex": tex_table("lrrrrr", *tables["contrasts"], True),
    }
    emit(files, write)
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    result = verify(parser.parse_args().write)
    print("OB minus BO (percentage points)", result["overall"]["OB_minus_BO_pp"])
