"""Evaluate two guide selections made before any of the crossed recoveries.

Select a single predeclared branch per rule and per handoff. Charge that
complete job, including all three traces and every failed search. The union
of successes over three branches is a descriptive ceiling only.
"""

from __future__ import annotations

import argparse
from collections import Counter
from itertools import product
from statistics import mean

import acg_layout_results as study
from acg_pair_outcomes import paired
from acg_report_io import DOC, TEX, actions, csv_text, emit, json_text, label, md_table, require, sha, tex_table

ROOT = study.FOLDER
GUIDES = study.GUIDES
POLICIES = (*GUIDES, "playback", "fastest", "score")
NAMES = ("Starting", "Standard", "Once", "Playback", "Fastest", "Score")
CELLS = tuple(product(study.MODES, study.HORIZONS))


def select(prediction: dict, branches: dict) -> dict:
    """Map policy names to role names, with one canonical record on early exits."""
    for g in GUIDES:
        r = branches[g]["row"]
        require(r["choice"] == prediction["choice"] and r["handoff"] == prediction["handoff"], "changed choice")
        require(r["guide"] == g and r["guide_sha256"] == prediction["guide_sha256"][g], "changed guide")
    choice = prediction["choice"]
    if choice is None:
        for key in ("terminal", "finish_ms", "input_sha256", "ticks", "end_frame"):
            require(len({e["row"][key] for e in branches.values()}) == 1, "early-exit mismatch")
        require(all(not e["row"]["path"] for e in branches.values()), "unplanned search")
        return dict.fromkeys(POLICIES, "source")
    require(all(e["row"]["path"] for e in branches.values()), "missing search")
    return {
        **{g: g for g in GUIDES},
        "playback": prediction["donor"],
        "fastest": choice["by_time"]["guide"],
        "score": choice["by_score"]["guide"],
    }


def assemble(generation, predictions, recovery):
    cases = []
    require(len(recovery) == 3 * len(predictions), "missing crossed guide")
    for key, prediction in sorted(predictions.items()):
        p = prediction["row"]
        branches = {g: recovery[*key, g] for g in GUIDES}
        assigned = select(p, branches)
        chosen = {name: branches[g] for name, g in assigned.items()}
        durations = {g: r["row"]["guide_ms"] for g, r in branches.items()}
        require(durations["source"] == p["base_ms"], "wrong starting time")
        for g in study.ARMS:
            require(generation[*key[:2], g]["row"]["finish_ms"] == durations[g], "incorrect restart time")
        best = min(durations.values())
        matches = [g for g, b in branches.items() if b["row"]["prefix_through_handoff_matches_guide"] is True]
        worked = [g for g, b in branches.items() if study.complete(b["row"])]
        choice = p["choice"]
        common = dict(
            track=key[0],
            replicate=key[1],
            receiver=key[2],
            mode=key[3],
            h=key[4],
            donor=p["donor"],
            b=p["b"],
            T=p["base_ms"],
            best_ms=best,
            handoff_frame=p["handoff"]["frame"],
            no_choice=int(choice is None),
            playback_exit=int(p["handoff"]["early"]),
            finished_during_playback=int(p["handoff"]["finished_during_playback"]),
            exact_guides="+".join(matches),
            exact_time_ms=min([durations[g] for g in matches], default=None),
            possible_finishes=len(worked),
            ceiling=int(bool(worked)),
            changes=int(0 < len(worked) < 3),
            score_guide=assigned["score"] if choice else None,
            fastest_guide=assigned["fastest"] if choice else None,
            score_ties=choice["by_score"]["ties"] if choice else None,
            fastest_ties=choice["by_time"]["ties"] if choice else None,
            differs=int(assigned["score"] != assigned["fastest"]),
        )
        for g in GUIDES:
            common[g + "_ms"] = durations[g]
            common[g + "_estimate"] = choice["scores"][g]["estimate"] if choice else None
            common[g + "_checkpoint_match"] = int(choice["scores"][g]["same_checkpoint"]) if choice else None
        for name, e in chosen.items():
            r = e["row"]
            common.update(
                {
                    name + "_finish_ms": r["finish_ms"],
                    name + "_finish": study.complete(r),
                    name + "_stage": study.stage(r),
                    name + "_actions": actions(r),
                    name + "_steps": r["ticks"],
                }
            )
        cases.append((common, chosen))
    return cases


def costs(entries):
    rows = [e["row"] for e in entries]
    direct = [r["ticks"] + (r["base_ms"] + 3 * r["finish_ms"] if r["finish_ms"] else 0) for r in rows]
    bounds = []
    for row in rows:
        stop = row["b"] + row["h"]
        limit = row["base_ms"] + 300
        bound = row["reference_ticks"] + stop + ((limit - stop + 999) // 1000) * 517_000 + 3 * limit + row["base_ms"]
        require(bound <= row["cap"] == 20_000_000, "binding cap")
        bounds.append(bound)
    v = study.verification(entries)
    require(
        sum(direct) == sum(r["ticks"] for r in rows) + v["immediate_replay"] + v["fresh_replay"],
        "separate verification charge",
    )
    return dict(
        trials=len(rows),
        steps=sum(r["ticks"] for r in rows),
        reference=sum(r["reference_ticks"] for r in rows),
        two_extra_traces=sum(r["reference_ticks"] - r["base_ms"] for r in rows),
        playback=sum(r["handoff"]["frame"] for r in rows),
        rollouts_and_actions=sum(d["steps"] for r in rows for d in r["path"]),
        verification=v,
        with_direct_checks=sum(direct),
        max_with_direct_checks=max(direct, default=0),
        max_bound=max(bounds, default=0),
        cpu_us=sum(r["cpu_us"] for r in rows),
        internal_ms=sum(r["wall_ms"] for r in rows),
        job_ms=sum(e["wall_ms"] for e in entries),
    )


def outcome(rows, cases, name):
    stats = study.condition(rows)
    gain = [
        max(0, c["best_ms"] - r["finish_ms"]) if r["finish_ms"] else 0 for r, (c, _) in zip(rows, cases, strict=True)
    ]
    checked = [r for r in rows if r["choice"]]
    return {
        **stats,
        "beats_fastest": sum(n > 0 for n in gain),
        "gain_over_fastest_ms": sum(gain),
        "guide_counts": {g: sum(r["guide"] == g for r in checked) for g in GUIDES},
        "checkpoint_mismatches": sum(not r["choice"]["scores"][r["guide"]]["same_checkpoint"] for r in checked),
        "work": costs([p[name] for c, p in cases]),
    }


def tally(cases):
    data = [c for c, _ in cases]
    decisions = [c for c in data if not c["no_choice"]]

    def transition(baseline, part):
        return paired((c["score_finish"], c[baseline + "_finish"]) for c in part)

    summary = dict(
        n=len(data),
        decisions=len(decisions),
        playback_exit=sum(c["playback_exit"] for c in data),
        playback_finish=sum(c["finished_during_playback"] for c in data),
        differing_outcome=sum(c["changes"] for c in data),
        any_finish=sum(c["ceiling"] for c in data),
        outcome_histogram={str(i): sum(c["possible_finishes"] == i for c in data) for i in range(4)},
        differs_from_fastest=sum(c["differs"] for c in data),
        ties={rule: sum(c[rule + "_ties"] > 1 for c in decisions) for rule in ("score", "fastest")},
        exact_match=sum(bool(c["exact_guides"]) for c in decisions),
        choices_by_pair=dict(sorted(Counter(c["fastest_guide"] + "_" + c["score_guide"] for c in decisions).items())),
        policies={name: outcome([p[name]["row"] for c, p in cases], cases, name) for name in POLICIES},
        vs={other: transition(other, data) for other in POLICIES if other != "score"},
        score_vs_fastest_on_disagreements=transition("fastest", [c for c in decisions if c["differs"]]),
        exact_vs_changed={
            status: {
                name: sum(c[name + "_finish"] for c in decisions if bool(c["exact_guides"]) == match)
                for name in POLICIES
            }
            for status, match in [("exact", True), ("changed", False)]
        },
    )
    for baseline, m in summary["vs"].items():
        require(m["first_only"] + m["both"] == summary["policies"]["score"]["finishes"], "score marginal")
        require(m["second_only"] + m["both"] == summary["policies"][baseline]["finishes"], "comparator marginal")
        require(sum(m.values()) == len(cases), "denominator")
    require(
        summary["decisions"] + summary["playback_exit"] + summary["playback_finish"] == summary["n"], "missing playback"
    )
    return summary


def condition_key(mode, h):
    return mode + "_" + str(h)


def part(cases, mode, h):
    return [(c, p) for c, p in cases if (c["mode"], c["h"]) == (mode, h)]


def group(cases):
    return {condition_key(m, h): tally(part(cases, m, h)) for m, h in CELLS}


def calculate():
    generation, qualification, prediction, recovery = (
        study.load(phase) for phase in ("generation", "qualification", "prediction", "recovery")
    )
    cases = assemble(generation, prediction, recovery)
    pooled = group(cases)
    require(len({v["n"] for v in pooled.values()}) == 1, "unbalanced prediction cases")
    tracks = {t: group([(c, p) for c, p in cases if c["track"] == t]) for t in study.TRACKS}
    directions = {a: group([(c, p) for c, p in cases if c["receiver"] == a]) for a in study.ARMS}
    primary = "exchange_8000"
    selected = {t: g[primary] for t, g in tracks.items() if g[primary]["n"]}
    sensitivity = {}
    for other in ("source", "fastest"):

        def delta(g, comparator=other):
            counts = g["vs"][comparator]
            return counts["first_only"] - counts["second_only"]

        changes = {t: delta(g) for t, g in selected.items()}
        sensitivity[other] = dict(
            mean_over_contributing_tracks_pp=100 * mean(changes[t] / g["n"] for t, g in selected.items()),
            leave_one_out_pp={
                t: 100 * (delta(pooled[primary]) - changes[t]) / (pooled[primary]["n"] - g["n"])
                for t, g in selected.items()
                if g["n"] < pooled[primary]["n"]
            },
        )
    work = study.accounting(generation, qualification, recovery)
    pred = list(prediction.values())
    work["prediction"] = dict(
        entries=len(pred),
        ticks=sum(e["row"]["ticks"] for e in pred),
        max_ticks=max(e["row"]["ticks"] for e in pred),
        cpu_us=sum(e["row"]["cpu_us"] for e in pred),
        internal_ms=sum(e["row"]["wall_ms"] for e in pred),
        job_ms=sum(e["wall_ms"] for e in pred),
    )
    total_steps = sum(s["ticks"] for s in work.values())
    replay_cost = sum(
        s["verification"]["immediate_replay"] + s["verification"]["fresh_replay"]
        for s in work.values()
        if "verification" in s
    )
    require(total_steps + replay_cost > 0, "cost inventory")
    return dict(
        ledger_sha256={phase: sha(ROOT / phase / "results.json") for phase in work},
        primary=primary,
        pooled=pooled,
        by_track=tracks,
        by_receiver=directions,
        descriptive_track_sensitivity=sensitivity,
        collection=work,
        all_study_steps=total_steps,
        all_study_direct_replay_checks=replay_cost,
        policy_across_conditions={name: costs([p[name] for c, p in cases]) for name in POLICIES},
    ), [c for c, _ in cases]


def tables(s):
    rows, pairs, choices = [], [], []
    for mode, h in CELLS:
        g = s["pooled"][condition_key(mode, h)]
        case = ("Own " if mode == "own" else "Borrowed ") + str(h // 1000)
        rows.append(
            [case, g["n"], *[g["policies"][p]["finishes"] for p in POLICIES], g["differing_outcome"], g["any_finish"]]
        )
        for baseline, title in [("source", "Starting"), ("fastest", "Fastest")]:
            c = g["vs"][baseline]
            pairs.append([case, title, c["both"], c["first_only"], c["second_only"], c["neither"]])
        for name, title in [("fastest", "Fastest"), ("score", "Score")]:
            p = g["policies"][name]
            choices.append(
                [
                    case,
                    title,
                    g["decisions"],
                    *[p["guide_counts"][k] for k in GUIDES],
                    g["ties"][name],
                    p["checkpoint_mismatches"],
                    p["new_actions"],
                    p["improved"],
                    p["beats_fastest"],
                ]
            )
    by_track = []
    for t, cells in s["by_track"].items():
        g = cells[s["primary"]]
        by_track.append(
            [
                label(t),
                g["n"],
                g["exact_match"],
                g["differs_from_fastest"],
                *[g["policies"][p]["finishes"] for p in ("source", "fastest", "score")],
                *[g["vs"][k][v] for k in ("source", "fastest") for v in ("first_only", "second_only")],
            ]
        )
    work = []
    for name, title in zip(POLICIES, NAMES, strict=True):
        w = s["policy_across_conditions"][name]
        v = w["verification"]
        work.append(
            [
                title,
                f"{w['steps'] / 1e6:.2f}",
                f"{v['immediate_replay'] / 1e6:.2f}",
                f"{v['fresh_replay'] / 1e6:.2f}",
                v["immediate_calls"] + v["fresh_calls"],
                f"{w['max_with_direct_checks'] / 1e6:.2f}",
                f"{w['cpu_us'] / 1e6:.1f}",
                f"{w['job_ms'] / 1000:.1f}",
            ]
        )
    return {
        "guide-results": (["Play (s)", "N", "Start", "Std", "Once", "Play", "Fast", "Score", "Vary", "Any"], rows),
        "guide-paired": (["Play (s)", "Baseline", "Both", "Score only", "Baseline only", "Neither"], pairs),
        "guide-choice": (["Play (s)", "Rule", "At", "Start", "Std", "Once", "Tie", "CP", "Act", "T", "Best"], choices),
        "guide-tracks": (["Track", "N", "Exact", "Diff", "Start", "Fast", "Score", "+S", "-S", "+F", "-F"], by_track),
        "guide-cost": (["Rule", "Pass", "Check", "Fresh", "Calls", "Max", "CPU", "Wall"], work),
    }


def markdown(s, t):
    g = s["pooled"][s["primary"]]
    src, fast = (g["vs"][name] for name in ("source", "fastest"))
    p = g["policies"]["score"]
    w = s["policy_across_conditions"]["source"]
    phases = s["collection"]
    dataset = md_table(
        ["Phase", "Jobs", "Steps", "CPU (s)", "Inside (s)", "Job wall (s)"],
        [
            [
                name,
                phases[name]["entries"],
                phases[name]["ticks"],
                f"{phases[name]['cpu_us'] / 1e6:.2f}",
                f"{phases[name]['internal_ms'] / 1000:.2f}",
                f"{phases[name]['job_ms'] / 1000:.2f}",
            ]
            for name in ("generation", "qualification", "prediction", "recovery")
        ],
    )
    return f"""# Choosing a guide at the handoff

[Design](choice-plan.md) · [Independent checks](choice-independent-review.md) · [Crossed guides](report.md)

After eight borrowed seconds the estimated finish rule completed {p["finishes"]} of {g["n"]} assignments.
Compared with keeping the starting lap, {src["both"]} finished under both policies,
{src["first_only"]} under the rule alone, {src["second_only"]} under the starting lap alone and
{src["neither"]} under neither. Against the fastest available lap, the corresponding counts
were {fast["both"]}, {fast["first_only"]}, {fast["second_only"]} and {fast["neither"]}.
The two selection rules gave different recommendations at {g["differs_from_fastest"]}
of {g["decisions"]} reached decisions. Their difference measures the added value of
this particular state comparison conditional on access to the same three complete laps.

{md_table(*t["guide-results"])}

N counts assignments, including all stops before search. Start, Std and Once keep
each of the three available guides fixed. Play follows the guide that supplied
the playback window. Fast chooses the quickest known lap. Score chooses the lowest
estimated time including state penalties at the handoff. Vary counts assignments
whose completion depends on the fixed guide. Any counts completion by at least one.
The union uses future results and serves only as an upper bound for these choices.

{md_table(*t["guide-paired"], left=2)}

Both selection rules choose once, before search. Ties favour the starting lap, then
Standard, then Once. The independent prediction stage recorded the unrounded values.
Every crossed job must reproduce its assignment's pre-search record. Scores change
the selected guide, which supplies both a scoring reference and controls for proposals.
The rules use one branch of this experiment per assignment. There was no independent
deployment trial.

{md_table(*t["guide-choice"], left=2)}

At counts decisions after fixed playback. The next three columns count guide selections.
Tie counts tied minima. CP counts selected guides with different checkpoint progress
at the closest position. Act counts assignments with any new commitment. T and Best count
strictly faster finishes than the starting time and the best previously available time,
respectively, over all assignments. For the main borrowed condition the Score policy gained
{p["gain_ms"]} ms summed over {p["improved"]} improvements on T, and {p["gain_over_fastest_ms"]}
ms over {p["beats_fastest"]} improvements on the fastest. Each sum credits zero to slower
finishes and failures. A faster prior lap may require restarting.

## Eight borrowed seconds by layout

{md_table(*t["guide-tracks"])}

Exact counts reached decisions with the entire input history through playback identical
to at least one prior solution at those ticks. Diff counts Score and Fast disagreements
in guide identity. The last four columns count wins and losses in completion for Score
against Start and against Fast. These are repeated conditions in selected pairs with
the same source and related streams on each layout. The extra layouts were previously
used for other studies. No random-track or independent-observation model is assumed.

## Accounting

{md_table(*t["guide-cost"])}

Across the four conditions, pass, immediate candidate replay and fresh-process replays are
in millions of steps. Calls are separate opaque verifier calls. Max is the largest measured
total per assignment in millions of steps including those direct replays. CPU and Wall
are seconds summed over the chosen branches. CPU is the internal pass timer. Wall includes
child startup and checking. These are measurements on a shared machine. Baselines were
instrumented identically. A starting-only implementation could omit {w["two_extra_traces"]:,}
steps used to build the other two traces. That implementation was not timed.

{dataset}

This is the complete collection cost for the nine-layout comparison, including prediction
overhead and all guide branches. It includes {s["all_study_steps"]:,} steps before
{s["all_study_direct_replay_checks"]:,} more for immediate and fresh-process replays.
CPU and Inside are summed internal CPU and wall times. Job wall sums elapsed child jobs,
including overhead. The step counts exclude acquisition of imported laps, simulator work
inside the verifier and stock-worker checks. Generation and qualification were shared.
Per-policy totals reuse observations. Adding the six policy rows would double-count work.

[Assignment data](../../../../results/research/acg-followup/layouts/recommendations.csv)
and [exact counts, costs and track sensitivity](../../../../results/research/acg-followup/layouts/choice-summary.json)
allow the comparisons to be reconstructed.
"""


def outputs(summary, assignments):
    t = tables(summary)
    files = {
        DOC / "layouts/choice-report.md": markdown(summary, t),
        ROOT / "choice-summary.json": json_text(summary),
        ROOT / "recommendations.csv": csv_text(assignments),
    }
    for key, (names, rows) in t.items():
        left = 2 if key in ("guide-paired", "guide-choice") else 1
        files[TEX / (key + ".tex")] = tex_table("l" * left + "r" * (len(names) - left), names, rows, True)
    return files


def compare_audit(summary, independent):
    for key, base in summary["pooled"].items():
        check = independent["conditions"][key]
        for name, p in base["policies"].items():
            q = check["policies"][name]
            for a, b in [
                ("finishes", "finishes"),
                ("new_actions", "acted"),
                ("improved", "wins_source"),
                ("gain_ms", "gain_source_ms"),
                ("beats_fastest", "wins_prior"),
                ("gain_over_fastest_ms", "gain_prior_ms"),
                ("ticks", "steps"),
            ]:
                require(p[a] == q[b], f"{key} {name} {a} independent result")
            cost = p["work"]
            require(q["including_replays"] == cost["with_direct_checks"], "independent replay accounting")
            require(q["cpu_us"] == cost["cpu_us"] and q["job_wall_ms"] == cost["job_ms"], "independent timing")
            require(q["rollout"] + q["commitment"] == cost["rollouts_and_actions"], "independent search accounting")
        for track, g, v in [
            ("total", base, check),
            *((t, summary["by_track"][t][key], z) for t, z in check["tracks"].items()),
        ]:
            counts = v["counts"]
            for field, a in [
                ("n", "n"),
                ("decisions", "choices"),
                ("exact_match", "exact_prefix"),
                ("differing_outcome", "outcome_varies"),
                ("any_finish", "any_finish"),
                ("differs_from_fastest", "differs_fastest"),
            ]:
                require(g[field] == counts[a], f"{key} {track} {field} independent count")
            for rule in ["score", "fastest"]:
                require(counts[rule + "_ties"] == g["ties"][rule], "selector ties")
                require(
                    counts[rule + "_checkpoint_mismatch"] == g["policies"][rule]["checkpoint_mismatches"],
                    "checkpoint mismatch count",
                )
                for guide in GUIDES:
                    require(
                        counts[rule + "_chose_" + guide] == g["policies"][rule]["guide_counts"][guide], "guide counts"
                    )
            for b, f in g["vs"].items():
                expected = dict(
                    both=f["both"], score_only=f["first_only"], baseline_only=f["second_only"], neither=f["neither"]
                )
                require(v["score_vs"][b] == expected, f"{key} {track} {b} independent transition")


def verify(write=False):
    import acg_guide_audit as audit

    independent = audit.verify()
    s, assignments = calculate()
    compare_audit(s, independent)
    emit(outputs(s, assignments), write)
    return s


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    s = verify(parser.parse_args().write)
    g = s["pooled"][s["primary"]]
    print("Eight borrowed seconds", g["n"], "assignments.", {p: v["finishes"] for p, v in g["policies"].items()})
    print("Score compared with starting", g["vs"]["source"], "and fastest", g["vs"]["fastest"])
