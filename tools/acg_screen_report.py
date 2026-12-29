"""What gets lost and what is saved by declining recovery at the handoff?"""

from __future__ import annotations

import argparse
from collections import Counter
from itertools import product

import acg_playback_transitions as old
import acg_screen_flags as flags
from acg_report_io import DOC, OUT, TEX, actions, csv_text, emit, gains, json_text, label, md_table, read, require, sha

RULES = (*flags.RULES, "increment")
NAMES = dict(lag="Lag", score="Score", rank="Rank", increment="Extra")
ORIGINAL = OUT / "transitions"
ADDITIONAL = OUT / "layouts"


def historical():
    cases, guarded, _, _ = old.paired_data()
    measures = {}
    entries = {}
    for (c, h, mode), r in guarded.items():
        key = (*c, mode, h)
        z = r["release"]
        terms = None
        if z:
            terms = z["lag"], z["value"]
            require(
                z["value"] == z["lag"] + 100 * z["distance"] + 20 * max(0, z["speed_deficit"]) + 5 * z["heading"],
                "original score identity",
            )
        measures[key] = terms
        entries[key] = (r, r["base_ms"], r["prefix_ticks"], None)
    require(len(cases) == 244 and len(entries) == 976, "original cohort")
    return assemble(entries, measures, flags.compute(measures)), list(old.TRACK_PAIRS), dict(old.DIGESTS)


def generated():
    import acg_layout_results as layout

    frozen = flags.confirm()
    prediction = layout.load("prediction")
    outcomes = layout.load("recovery")
    params = read(ADDITIONAL / "recovery/results.json")["parameters"]
    require(params["screen_sha256"] == sha(flags.FLAGS), "unbound screen")
    measures, entries = {}, {}
    for key, p in prediction.items():
        g = p["row"]
        branches = {name: outcomes[*key, name]["row"] for name in layout.GUIDES}
        source = branches["source"]
        c = g["choice"]
        require(all(b["choice"] == c and b["handoff"] == g["handoff"] for b in branches.values()), "handoff mismatch")
        s = c["scores"]["source"] if c else None
        measures[key] = (s["lag"], s["value"]) if s else None
        meta = dict(
            same_checkpoint=int(s["same_checkpoint"]) if s else None,
            exact_prefix=int(any(b["prefix_through_handoff_matches_guide"] for b in branches.values())) if s else None,
            standard_finish=layout.complete(branches["standard"]),
            once_finish=layout.complete(branches["once"]),
            choice_finish=layout.complete(branches[c["by_score"]["guide"]]) if c else layout.complete(source),
        )
        entries[key] = (source, source["reference_ticks"], source["handoff"]["frame"], meta)
    require(set(entries) == set(frozen) and flags.compute(measures) == frozen, "predictions changed during recovery")
    hashes = {phase: sha(ADDITIONAL / (phase + "/results.json")) for phase in ("prediction", "recovery")}
    hashes["screen_flags"] = sha(flags.FLAGS)
    return assemble(entries, measures, frozen), list(layout.TRACKS), hashes


def assemble(entries, measures, decisions):
    data = []
    for key, (r, reference, playback, meta) in sorted(entries.items()):
        track, *identity, receiver, mode, h = key
        require((track, receiver, mode, h) == (r["track"], r["receiver"], r["mode"], r["h"]), "screen row mismatch")
        path = r["path"]
        d = decisions[key]
        require(d["reached"] == bool(path) == (measures[key] is not None), "unexpected search status")
        if d["reached"]:
            lag, score = measures[key]
            require((lag > 300) == d["lag"] and (score > 300) == d["score"] and lag <= score, "absolute rules")
            require(playback == r["b"] + h, "wrong search start")
        else:
            lag, score = None, None
            require(not any(d.values()), "denying a handoff with no decision")
        work = sum(x["steps"] for x in path)
        require(work == r["ticks"] - reference - playback >= 0, "denial work")
        reason = r["terminal"]
        if reason == "no_candidate":
            reason = "later_empty" if actions(r) else "first_empty"
        elif not path:
            reason = "playback_exit" if reason == "deadline" else "playback_finish"
        row = dict(
            track=track,
            replicate_or_seed=identity[0],
            worker=identity[1] if len(identity) == 2 else None,
            receiver=receiver,
            mode=mode,
            h=h,
            reached=int(bool(path)),
            lag_ms=lag,
            score_ms=score,
            at_window_edge=int(lag in (-4000, 4000)),
            lag_equal=int(lag == 300),
            score_equal=int(score == 300),
            rank_tie=int(d["boundary_tie"]),
            deny_lag=int(d["lag"]),
            deny_score=int(d["score"]),
            deny_rank=int(d["rank"]),
            deny_increment=int(d["score"] and not d["lag"]),
            finish_ms=r["finish_ms"],
            finish=int(r["finish_ms"] is not None),
            improvement_ms=gains(r),
            starting_ms=r["base_ms"],
            reason=reason,
            actions=actions(r),
            calls=len(path),
            full_steps=r["ticks"],
            search_steps=work,
            reference_steps=reference,
            playback_steps=playback,
            extra_traces=reference - r["base_ms"],
        )
        if meta:
            row.update(meta)
        data.append(row)
    return data


def stats(subset):
    finished = [r for r in subset if r["finish"]]
    summary = dict(
        n=len(subset),
        finishes=len(finished),
        slower_than_start=sum(r["finish_ms"] > r["starting_ms"] for r in finished),
        gains=sum(r["improvement_ms"] > 0 for r in subset),
        gain_ms=sum(r["improvement_ms"] for r in subset),
        with_action=sum(r["actions"] > 0 for r in subset),
        calls=sum(r["calls"] for r in subset),
        total=sum(r["full_steps"] for r in subset),
        decision_steps=sum(r["search_steps"] for r in subset),
        two_references=sum(r["extra_traces"] for r in subset),
        stops=dict(sorted(Counter(r["reason"] for r in subset).items())),
        cost_by_stop={
            kind: sum(r["search_steps"] for r in subset if r["reason"] == kind)
            for kind in sorted({r["reason"] for r in subset})
        },
        window_edge=sum(r["at_window_edge"] for r in subset),
        lag_equal=sum(r["lag_equal"] for r in subset),
        score_equal=sum(r["score_equal"] for r in subset),
        rank_boundary_tie=sum(r["rank_tie"] for r in subset),
    )
    if subset and "choice_finish" in subset[0]:
        for k in ["standard_finish", "once_finish", "choice_finish"]:
            summary[k] = sum(r[k] for r in subset)
        summary.update(
            any_generated_with_source_failure=sum(
                not r["finish"] and (r["standard_finish"] or r["once_finish"]) for r in subset
            ),
            selected_with_source_failure=sum(not r["finish"] and r["choice_finish"] for r in subset),
            checkpoint_mismatch=sum(r["same_checkpoint"] == 0 for r in subset),
            matches_verified_prefix=sum(r["exact_prefix"] == 1 for r in subset),
            same_cp_count=sum(r["same_checkpoint"] == 1 for r in subset),
            same_cp_finished=sum(r["same_checkpoint"] == 1 and r["finish"] for r in subset),
        )
    return summary


def pct(part, total):
    return 100 * part / total if total else None


def analyze(rows, check_rank=True):
    base = stats(rows)
    result = dict(assigned=base, reached=sum(r["reached"] for r in rows))
    for rule in RULES:
        skips = [r for r in rows if r["deny_" + rule]]
        cut = stats(skips)
        cost = cut["decision_steps"]
        require(
            base["total"] - cost
            == sum(
                r["reference_steps"] + r["playback_steps"] + (0 if r["deny_" + rule] else r["search_steps"])
                for r in rows
            ),
            "work recalculation",
        )
        result[rule] = dict(
            skipped=cut,
            finishes=base["finishes"] - cut["finishes"],
            gains=base["gains"] - cut["gains"],
            retained_gain_ms=base["gain_ms"] - cut["gain_ms"],
            steps=base["total"] - cost,
            saved_pct=pct(cost, base["total"]),
            saved_lean_pct=pct(cost, base["total"] - base["two_references"]),
            denied_pct=pct(cut["n"], result["reached"]),
            loss_pct=pct(cut["finishes"], base["finishes"]),
        )
    lag, score, rank, extra = [result[k]["skipped"] for k in RULES]
    if check_rank:
        require(lag["n"] == rank["n"], "unmatched counts in group")
    for stat in ("n", "finishes", "decision_steps", "gains", "gain_ms"):
        require(lag[stat] + extra[stat] == score[stat], "score versus lag accounting")
    selected = [
        [r for r in rows if (r["deny_lag"], r["deny_rank"]) == denied] for denied in [(1, 1), (1, 0), (0, 1), (0, 0)]
    ]
    result["lag_rank_joint"] = dict(
        zip(["both", "lag_only", "rank_only", "neither"], map(stats, selected), strict=True)
    )
    return result


def summary(data, tracks, hashes):
    conditions = {}
    for mode, h in product(("own", "exchange"), (3000, 8000)):
        part = [r for r in data if r["h"] == h and r["mode"] == mode]
        conditions[f"{mode}_{h}"] = dict(
            total=analyze(part),
            tracks={t: analyze([r for r in part if r["track"] == t]) for t in tracks},
            directions={a: analyze([r for r in part if r["receiver"] == a], False) for a in ("standard", "once")},
        )
    return dict(sources=hashes, all_cases=analyze(data), conditions=conditions)


def value(v):
    return f"{v:.2f}" if v is not None else "--"


def tables(summary):
    def overall(x, play, rule):
        d = x[rule]
        c = d["skipped"]
        return [
            play,
            NAMES[rule],
            x["assigned"]["n"],
            x["reached"],
            x["assigned"]["finishes"],
            c["n"],
            c["finishes"],
            c["gains"],
            c["gain_ms"],
            f"{c['decision_steps'] / 1e6:.2f}",
            value(d["saved_pct"]),
        ]

    cells = []
    for key, group in summary["conditions"].items():
        play, h = key.split("_")
        caption = ("Own " if play == "own" else "Borrowed ") + str(int(h) // 1000)
        cells.extend(overall(group["total"], caption, r) for r in flags.RULES)
    cells.extend(overall(summary["all_cases"], "All", r) for r in flags.RULES)
    header = ["Play (s)", "Rule", "N", "At", "Fin", "Stop", "Lost", "Wins", "ms", "Steps", r"Saved"]
    by_track = []
    for t, x in summary["conditions"]["exchange_8000"]["tracks"].items():
        row = [label(t), x["assigned"]["n"], x["reached"], x["assigned"]["finishes"]]
        for rule in flags.RULES:
            stats = x[rule]["skipped"]
            row.extend([stats["n"], stats["finishes"], value(x[rule]["saved_pct"])])
        by_track.append(row)
    return (header, cells), (
        ["Track", "N", "At", "Fin", "Lag", "Lost", "Saved", "Score", "Lost", "Saved", "Rank", "Lost", "Saved"],
        by_track,
    )


def prose(summary, additional, tbl):
    ds = "additional" if additional else "original"
    folder = "layouts" if additional else "transitions"
    obs = summary["conditions"]["exchange_8000"]["total"]
    all_s = summary["all_cases"]
    lag, score, rank, extra = (obs[r]["skipped"] for r in RULES)
    base = obs["assigned"]
    not_recorded = base["n"] - obs["reached"]
    offer = md_table(
        ["Set", "N", "Actions", "Finishes", "Wins", "Decision steps"],
        [
            [title, counts["n"], counts["with_action"], counts["finishes"], counts["gains"], counts["decision_steps"]]
            for title, counts in zip(
                ["Both", "Lag alone", "Rank alone", "Neither"],
                (obs["lag_rank_joint"][j] for j in ["both", "lag_only", "rank_only", "neither"]),
                strict=True,
            )
        ],
    )
    variation = ""
    if additional:
        other = md_table(
            [
                "Deny",
                "N",
                "CP differs",
                "Known",
                "Standard",
                "Once",
                "Either after failure",
                "Chosen",
                "Chosen after failure",
            ],
            [
                [
                    NAMES[rule],
                    d["n"],
                    *[
                        d.get(k, 0)
                        for k in [
                            "checkpoint_mismatch",
                            "matches_verified_prefix",
                            "standard_finish",
                            "once_finish",
                            "any_generated_with_source_failure",
                            "choice_finish",
                            "selected_with_source_failure",
                        ]
                    ],
                ]
                for rule in RULES
                for d in [obs[rule]["skipped"]]
            ],
        )
        variation = f"""## Dependence on the guide after eight borrowed seconds

{other}

For each rejection set CP differs counts comparisons where the nearest starting
position had different checkpoint progress. Known counts input histories identical
through handoff to any of the three verified laps. Standard and Once count
completions using those guides. Either after failure counts cases of starting-guide
failure with at least one such success, an upper bound using future knowledge.
Chosen refers to the pre-recorded one-pass selection, also shown on starting-guide failures.
Extra is the additional rejection set under Score compared with Lag.
A change in reference alters the proposed inputs, alignment and scoring.
With Lag, omitting the two extra guide traces from the denominator would give
{value(obs["lag"]["saved_lean_pct"])}% savings. This is a sensitivity calculation.

"""
    status = (
        "The plan and flags preceded this panel's recovery attempts. All nine layouts had prior exposure."
        if additional
        else "The test was suggested by these known outcomes. This panel is a retrospective description."
    )
    return f"""# Declining to search on the {ds} panel

[Design and prior observations](../layouts/screen-plan.md). {status}

After eight borrowed seconds, {obs["reached"]} of {base["n"]} assignments reached a decision.
{not_recorded} outcomes incurred no search charge and are kept unchanged. Lag would have
skipped {lag["n"]} searches, losing {lag["finishes"]} of {base["finishes"]} finishes and
saving {value(obs["lag"]["saved_pct"])}% of all steps. Across all {all_s["assigned"]["n"]}
assignments it would save {value(all_s["lag"]["saved_pct"])}%.
No zero in these data establishes a safe rule for another search.

{md_table(*tbl[0], left=2)}

At counts reached decisions. Fin is the original finish count and Stop is
the number denied at handoff. Lost gives skipped finishes, Wins counts the skipped
improvements on the starting lap, and ms sums their positive gain. Steps are millions
avoided. Saved is the percentage of the complete measured pass cost including
reference, prefix and fixed playback. Neither reaching the handoff nor building
the guide traces is free. Only decision work can be saved here. We use logged
calls without estimating wall time, scoring overhead, simulator setup, acquisition
or verification.

At a reached handoff match the nearest starting position in a ±4 s window.
Lag declines when elapsed time minus matched time exceeds 300 ms.
Score adds the usual nonnegative penalties before applying the same threshold.
The 300 ms allowance is fixed in the task. Neither test accounts for future
catch-up. The nearest position may describe a different section of the course.

## Eight borrowed seconds by layout

{md_table(*tbl[1])}

Score denied {extra["n"]} more than Lag, of which
{extra["finishes"]} finished and {extra["gains"]} improved the starting lap.
The full Score screen would have skipped {score["n"]} searches. A different
rejection rate complicates a direct performance comparison.

Rank selects the {rank["n"]} highest scores for rejection with counts fixed
to match Lag separately for each track and condition. This batch comparison requires
other assignments' handoff scores. It is unavailable as a stand-alone online rule.
There were {base["rank_boundary_tie"]} cases tied across the ranking boundary,
{base["lag_equal"]} with lag exactly 300 ms, {base["score_equal"]} with score exactly
300 ms, and {base["window_edge"]} matched at a ±4 s boundary. The ledgers
cannot identify ties among closest positions.

{offer}

The entries are the four rejection sets for Lag and Rank. Actions counts attempts
that committed a new action. Decision steps give the recorded work after
handoff in that set. Neither includes {not_recorded} assignments without a new decision.

{variation}[Case data](../../../../results/research/acg-followup/{folder}/screen.csv)
and [all counts by track, receiver and condition](../../../../results/research/acg-followup/{folder}/screen.json)
include the early exits and the complete stop breakdown. Rates for empty strata are undefined.
"""


def verify(additional=False, write=False):
    from acg_report_io import tex_table

    data, tracks, hashes = generated() if additional else historical()
    s = summary(data, tracks, hashes)
    if not additional:
        lag = s["conditions"]["exchange_8000"]["total"]["lag"]["skipped"]
        require((lag["n"], lag["finishes"], lag["decision_steps"]) == (158, 0, 110_747_358), "original lag result")
        score = s["conditions"]["exchange_8000"]["total"]["score"]["skipped"]
        require(
            (score["n"], score["finishes"], score["decision_steps"]) == (192, 5, 271_652_349), "original score result"
        )
        require(s["all_cases"]["lag"]["skipped"]["decision_steps"] == 118_911_481, "overall lag cost")
    folder = "layouts" if additional else "transitions"
    name = "screen-new" if additional else "screen-original"
    tbl = tables(s)
    # The six own-playback rows in the original panel are all zero for screening.
    shown = tbl[0][1]
    if not additional:
        require(all(r[5] == 0 for r in shown if r[0].startswith("Own")), "an original own pass was rejected")
        shown = [r for r in shown if not r[0].startswith("Own")]
    emit(
        {
            DOC / folder / "screen.md": prose(s, additional, tbl),
            OUT / folder / "screen.json": json_text(s),
            OUT / folder / "screen.csv": csv_text(data),
            TEX / (name + ".tex"): tex_table("llrrrrrrrrr", tbl[0][0], shown, True),
            TEX / (name + "-tracks.tex"): tex_table("lrrrrrrrrrrrr", *tbl[1], True),
        },
        write,
    )
    return s


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--additional", action="store_true")
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    result = verify(args.additional, args.write)
    for rule in RULES:
        r = result["conditions"]["exchange_8000"]["total"][rule]
        print(rule, "declined", r["skipped"]["n"], "lost", r["skipped"]["finishes"], "saved %", r["saved_pct"])
