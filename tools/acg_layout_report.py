"""Public report and publication tables for the three-guide follow-up."""

import argparse
from itertools import product

import acg_layout_results as results
from acg_report_io import (
    DOC,
    OUT,
    TEX,
    csv_text,
    emit,
    json_text,
    label,
    md_table,
    pattern,
    require,
    tex_table,
)

TRACKS, ARMS, GUIDES = results.TRACKS, results.ARMS, results.GUIDES
HORIZONS = ("3000", "8000")
STAGES = ("deadline", "playback_finish", "first_empty", "later_empty", "limit", "finish")
TARGET = OUT / "layouts"
WINDOW = {"own": "Own", "exchange": "Borrowed"}


def pp(v):
    return "---" if v is None else f"{v:+.1f}"


def counts(d):
    if not d["n"]:
        return ("---",) * 4
    return tuple(d["paired"][k] for k in ("both", "first_only", "second_only", "neither"))


def flow_row(track, flow, whole):
    f = flow["finishes"]
    g = flow["opening"]
    own, b = whole["own"], whole["borrowed"]
    return [
        track,
        flow["attempted"],
        f["standard"],
        f["once"],
        flow["paired"]["both"],
        flow["eligible"],
        g["cut_after_2s"],
        f"{g['distance_m']['median'] * 100:.2f}" if flow["eligible"] else "---",
        g["standard"]["prefixes"],
        g["once"]["prefixes"],
        own["finishes"],
        b["finishes"],
    ]


def study_row(label, study, guide="source"):
    d = study["gaps"][guide]
    a, b = (d[str(h)] for h in HORIZONS)
    if not study["receivers"]:
        return [label, 0, *(["---"] * 7)]
    return [
        label,
        study["receivers"],
        a["first"],
        a["second"],
        pp(a["difference_pp"]),
        b["first"],
        b["second"],
        pp(b["difference_pp"]),
        pp(d["change_pp"]),
    ]


def pairing_tables(study):
    rows = []
    for g, h in product(GUIDES, HORIZONS):
        a = study["gaps"][g][h]
        rows.append([g.title(), h[0], a["n"], *counts(a), pp(a["difference_pp"])])
    return rows


def guided(study):
    rows = []
    for mode, h in product(WINDOW, HORIZONS):
        d = study["guides"][mode][h]
        x = d["comparisons"]["matching_vs_other"]
        rows.append(
            [WINDOW[mode], h[0], x["n"], x["first"], x["second"], *counts(x), pp(x["difference_pp"]), d["changed"]]
        )
    return rows


def build(stats):
    main = stats["overall"]
    flow = [flow_row(label(t), stats["flow_by_track"][t], stats["whole_by_track"][t]) for t in TRACKS]
    flow.append(flow_row("All", stats["flow"], stats["whole"]))
    tracks = [study_row(label(t), stats["by_track"][t]) for t in TRACKS]
    tracks.append(study_row("All", main))
    tracks.extend(study_row(arm.title(), stats["by_receiver"][arm]) for arm in ARMS)
    tracks.append(study_row("Early cut", stats["restricted"]["cut_by_2s"]))
    tracks.append(study_row("Different", stats["restricted"]["both_windows_different"]))
    policies = [study_row(g.title(), main, g) for g in GUIDES]
    stages = []
    controls = []
    for g, h, m in product(GUIDES, HORIZONS, WINDOW):
        c = main["gaps"][g][h][WINDOW[m].lower()]
        tally = [c["stages"].get(stage, 0) for stage in STAGES]
        require(sum(tally) == c["n"], "unknown layout outcome")
        stages.append([g.title(), h[0], WINDOW[m], *tally, c["improved"], c["gain_ms"], f"{c['ticks']:,}"])
        controls.append(
            [
                g.title(),
                h[0],
                WINDOW[m],
                c["n"],
                c["new_actions"],
                c["windows_matching_guide"],
                c["prefix_matching_guide"],
                c["no_handoff"],
                c["short_guide"],
            ]
        )
    transitions = []
    for m, h in product(WINDOW, HORIZONS):
        d = main["guides"][m][h]
        for key, data in d["comparisons"].items():
            transitions.append([WINDOW[m], h[0], key.replace("_vs_", " vs "), *counts(data), pp(data["difference_pp"])])
    equal = []
    for g in GUIDES:
        w = stats["track_sensitivity"][g]
        omit = list(w["leave_out_change_pp"].values())
        equal.append(
            [
                g.title(),
                w["contributing_tracks"],
                pp(main["gaps"][g]["change_pp"]),
                pp(w["equal_track_change_pp"]),
                pp(min(omit, default=None)),
                pp(max(omit, default=None)),
            ]
        )
    work = []
    for phase, values in stats["work"].items():
        v = values["verification"]
        work.append(
            [
                phase.title(),
                values["entries"],
                f"{values['ticks']:,}",
                v["immediate_calls"],
                f"{v['immediate_replay']:,}",
                v["fresh_calls"],
                f"{v['fresh_replay']:,}",
                v["strict_violations"],
            ]
        )
    gaps = ["Group", "N", "Own 3", "Borr. 3", "D(3)", "Own 8", "Borr. 8", "D(8)", "Change"]
    return dict(
        flow=(["Track", "Pairs", "Std", "Once", "Both", "In", "Late", "cm", "P1", "P2", "Own", "Swap"], flow),
        tracks=(gaps, tracks),
        guide_gaps=(gaps, policies),
        pairing=(["Guide", "s", "N", "Both", "Own only", "Borrowed only", "Neither", "Gap"], pairing_tables(main)),
        matched=(
            ["Window", "s", "N", "Match", "Other", "Both", "M only", "O only", "Neither", "Gap", "Any"],
            guided(main),
        ),
        stages=(
            ["Guide", "s", "Window", "Early", "Play", "First", "Later", "Limit", "End", "Wins", "ms", "Steps"],
            stages,
        ),
        controls=(["Guide", "s", "Window", "N", "Act", "Tape", "Prefix", "No search", "Short"], controls),
        transitions=(["Window", "s", "Comparison", "Both", "First only", "Second only", "Neither", "Gap"], transitions),
        weights=(["Guide", "Layouts", "Pooled", "Equal", "Min", "Max"], equal),
        work=(["Stage", "Jobs", "Metered", "Calls", "Replay", "Calls", "Replay", "Late"], work),
    )


def markdown(stats, tables):
    t = {k: md_table(*v) for k, v in tables.items()}
    g = stats["flow"]
    geo = g["opening"]
    close = stats["closest_pair"]
    whole = stats["whole"]
    borrowed = whole["borrowed"]
    main = stats["overall"]
    s3, s8 = (stats["different_only"][h] for h in HORIZONS)
    n = main["receivers"]
    ref = stats["work"]["recovery"]
    guides = stats["audit"]["counts"]
    prefix = ", ".join(f"{who.title()} in {geo[who]['matches_source']}" for who in ARMS)
    windows = []
    for h in HORIZONS:
        ex = geo[h]
        matches = ex["source_matches"]
        windows.append([h[0], ex["identical"], ex["changed_ticks"]["median"], matches["standard"], matches["once"]])
    distinct = md_table(
        tables["guide_gaps"][0],
        [
            study_row(group + " " + guide.title(), stats[key], guide)
            for group, key in (("Three", "all_guides_distinct"), ("Two", "repeated_guide"))
            for guide in GUIDES
        ],
    )
    coincidence = md_table(["s", "Identical", "Median changed", "Standard matches", "Once matches"], windows)
    return f"""# What changes when the planner follows a different lap?

This [exploratory extension](protocol.md) covers all nine remaining official layouts after
excluding the original five, Summer 4 and two follow-up pilots. These layouts were
already used in a scoring comparison. The pair-generation and recovery labels are new.
Eight generation streams per layout produced 144 attempted one-pass solutions.
All 72 pair attempts count in the eligibility flow. These results are kept separate
from the original cohort.

## Eligibility and whole replays

Std and Once count generation finishes. Both requires two. In gives the number of
eligible pairs, including cuts later than two seconds (Late). The cm column gives
median eligible separation at the cut. P1 and P2 count distinct prefixes within each
arm by layout, cut and input digest. Own and Swap give whole-continuation finishes
within two seconds of T, each out of twice In. Zero eligible pairs provide no
recovery rate. D, S and W denote Desert, Summer and Winter.

{t["flow"]}

The exclusions, with overlaps allowed, were {pattern(g["exclusions"])}. The
[flow ledger](../../../../results/research/acg-followup/layouts/selection.csv) retains every attempt.
Eligible cut times in milliseconds (pair counts) were {pattern(geo["cut_ms"])}.
Of {geo["n"]} pairs, {geo["near"]} were near at the cut by the original thresholds,
{geo["same_checkpoint"]} had the same checkpoint index and {geo["same_exposed_state"]} had
identical exposed car-state digests. Median separation was
{100 * geo["distance_m"]["median"]:.3f} cm and median heading difference
{geo["heading_deg"]["median"]:.3f} degrees. Prefixes matched the starting lap
with {prefix} cases. Counting track, cut and inputs, the {geo["standard"]["prefixes"]}
Standard and {geo["once"]["prefixes"]} Once prefixes represent
{geo["standard"]["input_sequences"]} and {geo["once"]["input_sequences"]} different input
sequences, respectively. These observations describe selected pairs.
The qualifying originals represent {g["distinct_laps"]["standard"]} distinct Standard and
{g["distinct_laps"]["once"]} distinct Once laps, grouped by track, time and input digest.

The closest pair, selected after measuring the distances, was {close["track"]} replicate
{close["replicate"]}. At {close["b"]} ms it differed by {close["distance_m"] * 1000:.3f} mm and
{close["heading_deg"]:.5f} degrees after {close["prefix_changes"]} different input ticks.
The next {close["standard_exchange_first_difference_ms"]} inputs agreed. Own times were
{close["standard_own_finish_ms"]} and {close["once_own_finish_ms"]} ms.
The exchanged laps were followed until completion or {close["limit_ms"]} ms.
The [cut table](../../../../results/research/acg-followup/layouts/openings.csv) includes every eligible pair.

Among eligible pairs, {whole["equal_suffix_pairs"]} had identical suffixes after padding
with the last input through T + 2 s. In {borrowed["changed"]}/{borrowed["n"]} whole swaps
the applied controls changed before the earlier of the run ending and the receiver's
original finish. Of {borrowed["finishes"]} whole swaps finishing by T + 2 s,
{borrowed["by_300"]} also finished by T + 300 ms. Among the {borrowed["near"]} near cases,
{borrowed["near_finished"]} whole swaps finished. The whole replays impose no intermediate cutoff.

## Are the windows actually different?

Identical counts pairs with the same planned controls. Changed counts ticks whose
four-key patterns differ. Matches compare each arm's window with the starting lap.

{coincidence}

## Own and borrowed playback under a common guide

At each duration, apply the receiver's own or its partner's controls, then replan
using the named reference in all four prefix and window combinations. The guide
determines alignment, edit proposals and scoring jointly. All guides keep the same
source-based checkpoint times and final allowance of 300 ms. The two verified guides
contain privileged future information. Attempts stopped during playback retain all
three guide labels.

The primary comparison uses the starting lap (Source). N counts receivers, two per
eligible pair. D is the own-minus-borrowed gap in percentage points. Change is D(8)
minus D(3) in points. The last four rows show the two receiving directions and two
overlapping restrictions. Early cut means b at one or two seconds. Different requires
different windows at both durations.

{t["tracks"]}

With a separate different-window filter at each duration, {s3["receivers"]} and
{s8["receivers"]} receivers remained and the corresponding source gaps were
{pp(s3["gaps"]["source"]["difference_pp"])} and {pp(s8["gaps"]["source"]["difference_pp"])}
points. Their denominators can differ.

### Three reference assignments

{t["guide_gaps"]}

{t["pairing"]}

The Equal column gives each contributing layout the same weight. Min and Max are changes obtained by
omitting one contributing layout at a time, weighting retained pairs equally.

{t["weights"]}

### How often do guides coincide?

In {g["identical_full_guides"]["standard"]} qualifying pairs Standard reproduced the starting
tape exactly. Once did so in {g["identical_full_guides"]["once"]}. The table separates cases
with three different guide tapes from cases with only two distinct tapes. The split was
added after seeing the generation and qualification results. Other properties of the
pairs can differ as well.

{distinct}

## Identical handoff, different guide

Match uses the verified lap that supplied the fixed window. Other uses the remaining
verified lap. For borrowed playback this is donor versus receiver, the primary crossed
comparison. For own playback the roles reverse. Gap is Match minus Other, in points.
M only and O only count discordant pairs. Any counts a change across any of the
three guides, including Source, at fixed assigned handoff.

{t["matched"]}

Across {4 * n} scheduled assignments, {main["any_guide_difference"]} changed finish status
under at least one guide. {guides.get("playback_deadlines", 0)} were stopped early and
{guides.get("playback_finishes", 0)} finished during playback, before any opportunity for
the guide to act. The [handoff table](../../../../results/research/acg-followup/layouts/handoffs.csv)
preserves those assignments. Matching handoff digests and draws do not establish
equality of every hidden simulation state. Post-hoc selection of a successful guide
would require knowing its outcome.

{t["transitions"]}

## Search stages, gains and work

Early and Play refer to a deadline stop or finish during playback. First and Later
are an empty first or subsequent pool. Limit is an unfinished pass at the final cap.
End is a finish under newly chosen controls. These six columns partition each row.
Wins count finishes faster than T. Gain in ms sums savings with failures and all
non-improvements counted as zero.

{t["stages"]}

Act requires at least one new commitment. Tape is equality between the planned window
and the guide at those ticks. Prefix requires a reached handoff and a match from tick
zero. No search counts missing handoffs. Short counts guides whose last point is more
than four seconds before the final limit. The audit found {guides["pools_past_guide_window"]}
decision pools beyond the last possible guide match, of which
{guides["empty_pools_past_guide_window"]} were empty.

{t["controls"]}

### Separate accounting for the three phases

The first Calls and Replay columns count the original verification requests and the
explicit replay steps at acquisition. The second pair records the extra independent
processes using the same engine. Late counts successful recordings with any strict
source checkpoint deadline violation. Whole playback used no such deadline.

{t["work"]}

Recovery used {ref["references"]:,} steps to construct all three traces,
{ref["playback"]:,} to play the assigned inputs and {ref["proposals_and_actions"]:,}
for proposals and commitments. The maximum charged attempt used {ref["max_ticks"]:,}
of 20 million steps. Game-verifier internals and nonphysics costs are outside
the meter. See the [summary](../../../../results/research/acg-followup/layouts/summary.json)
for every direction and layout, exclusions, exact paired outcomes, sensitivity and
crossing counts. [Independent checks](independent-review.md) describe the reduced evidence.
This is a conditional comparison within a single offline game and selection mechanism.
It cannot establish an optimal guide or general transfer threshold.
"""


def verify(write=False):
    summary, flow, measurements, handoffs = results.records()
    tables = build(summary)
    files = {
        DOC / "layouts/report.md": markdown(summary, tables),
        TARGET / "summary.json": json_text(summary),
        TARGET / "selection.csv": csv_text(flow),
        TARGET / "openings.csv": csv_text(measurements),
        TARGET / "handoffs.csv": csv_text(handoffs),
    }
    for table, alignment in dict(
        flow="lrrrrrrrrrrr",
        tracks="lrrrrrrrr",
        guide_gaps="lrrrrrrrr",
        pairing="lrrrrrrr",
        matched="lrrrrrrrrrr",
        stages="lrlrrrrrrrrr",
        controls="lrlrrrrrr",
        transitions="lrllrrrr",
        work="lrrrrrrr",
    ).items():
        files[TEX / ("layouts-" + table.replace("_", "-") + ".tex")] = tex_table(alignment, *tables[table], True)
    emit(files, write)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    stats = verify(parser.parse_args().write)
    print("Eligible pairs", stats["flow"]["eligible"], "of", stats["flow"]["attempted"])
    for guide in GUIDES:
        print(guide, "change in gap (pp)", pp(stats["overall"]["gaps"][guide]["change_pp"]))
    print(
        "Borrowed, matching minus other guide (pp)",
        [
            pp(stats["overall"]["guides"]["exchange"][h]["comparisons"]["matching_vs_other"]["difference_pp"])
            for h in HORIZONS
        ],
    )
