"""Check the initial-commitment rule in the separate nine-layout panel.

The round-zero paths are part of the original crossed comparison. Never count
those twice. Every policy sees outcomes of later rounds only after admission.
"""

import argparse
from itertools import permutations

from acg_incumbent_choices import ARMS, FOLDER, ledger
from acg_report_io import DOC, TEX, actions, csv_text, emit, json_text, label, md_table, require, sha, tex_table
from acg_restart_filter import FRESH, route
from acg_retry_budget import reserve as one_trace

RULES = ("default", "filtered")
FIRST = {"deadline": "Playback", "first_empty": "First", "later_empty": "Later", "limit": "Limit", "finish": "Finish"}
DOCS = DOC / "layouts"


def reserve(r):
    # Keep the starting trace and direct replay ceiling, then pay for the two solution traces.
    return one_trace(r) + r["reference_ticks"] - r["base_ms"]


def charge(r):
    f = r["finish_ms"]
    require((f is not None) == (r["verified"] is True) == (r["terminal"] == "finish"), "unchecked result")
    return r["ticks"] + (r["base_ms"] + 3 * f if f else 0)


def stage(r):
    if r["terminal"] == "no_candidate":
        return "later_empty" if actions(r) else "first_empty"
    require(r["terminal"] in FIRST, "unknown stop stage")
    return r["terminal"]


def panel():
    eligible = {k for k, e in ledger("qualification").items() if e["qualification"]["eligible"]}
    require(len(eligible) == 54, "eligibility")
    gen = ledger("generation")
    first = ledger("recovery")
    more = ledger("retries")
    keys = [(*pair, arm) for pair in sorted(eligible) for arm in ARMS]
    require(set(more) == {(*k, i) for k in keys for i in FRESH}, "wrong fresh jobs")
    bank = {i: {} for i in (0, *FRESH)}
    saved = {}
    fields = (
        "track",
        "replicate",
        "receiver",
        "donor",
        "guide",
        "base_ms",
        "guide_ms",
        "b",
        "mode",
        "h",
        "guide_sha256",
        "reference_ticks",
        "prefix_sha256",
        "lock_sha256",
        "checkpoint_limits",
        "handoff",
    )
    for k in keys:
        old = first[*k, "exchange", 8000, "source"]
        s = old["row"]
        saved[k] = gen[k]["row"]["finish_ms"]
        require(
            s["reference_ticks"] == s["base_ms"] + sum(gen[*k[:2], a]["row"]["finish_ms"] for a in ARMS),
            "trace charges",
        )
        streams = set()
        for i in bank:
            e = more[*k, i] if i else old
            r = e["row"]
            require(all(r[field] == s[field] for field in fields), "fresh handoff changed")
            require((r["track"], r["replicate"], r["receiver"]) == k and r["guide"] == "source", "identity")
            require(0 < charge(r) <= reserve(r), "attempt over reserve")
            require(r["stream"] not in streams, "stream reuse")
            streams.add(r["stream"])
            extra = e["acquisition_verification_replay_ticks"]
            if e["verification"]:
                extra += e["verification"]["verification_replay_ticks"]
            require(r["ticks"] + extra == charge(r), "direct replay work")
            bank[i][k] = r
    for i in bank:
        for p in eligible:
            require(len({bank[i][*p, a]["stream"] for a in ARMS}) == 1, "unpaired streams")
    return bank, saved


def visit(keys, bank, streams, filtered):
    log = []
    paid, results, waves = route(
        keys, bank, streams=streams, filter_first=filtered, reserve=reserve, charge=charge, journal=log
    )
    require(sum(x["cost"] for x in log) == sum(paid.values()), "journal")
    budget = sum(reserve(bank[0][k]) for k in keys)
    return dict(ledger=log, winners=results, waves=waves, paid=paid, cap=budget)


def differences(keys, left, right):
    x, y = left["winners"], right["winners"]
    return dict(
        n=len(keys),
        default=len(x),
        filtered=len(y),
        both=len(x.keys() & y.keys()),
        default_only=len(x.keys() - y.keys()),
        filtered_only=len(y.keys() - x.keys()),
        neither=len(keys) - len(x.keys() | y.keys()),
        delta=len(y) - len(x),
        changed_stream=sum(x[k][0] != y[k][0] for k in x.keys() & y.keys()),
        changed_time=sum(x[k][1] != y[k][1] for k in x.keys() & y.keys()),
        cap=left["cap"],
        default_steps=sum(left["paid"].values()),
        filtered_steps=sum(right["paid"].values()),
        default_retries=len(left["paid"]) - len(keys),
        filtered_retries=len(right["paid"]) - len(keys),
        omitted=len(left["paid"].keys() - right["paid"].keys()),
        admitted_instead=len(right["paid"].keys() - left["paid"].keys()),
    )


def outcomes(keys, bank, winners, saved):
    better = [max(0, bank[0][k]["base_ms"] - v[1]) for k, v in winners.items()]
    own = [max(0, saved[k] - v[1]) for k, v in winners.items()]
    require(set(winners) <= set(keys), "foreign winner")
    return dict(
        finishes=len(winners),
        beats_start=sum(t > 0 for t in better),
        gain_start=sum(better),
        beats_receiver=sum(t > 0 for t in own),
        gain_receiver=sum(own),
    )


def summaries(bank, saved):
    allkeys = list(bank[0])
    tracks = sorted({k[0] for k in allkeys})
    require(len(tracks) == 9, "layout count")
    statistics = {}
    order_stats = {}
    journal = []
    raw = {}
    for order in permutations(FRESH):
        permutation = "".join(map(str, order))
        by_track = {}
        for t in tracks:
            keys = [k for k in allkeys if k[0] == t]
            visits = [visit(keys, bank, order, v) for v in (False, True)]
            d = by_track[t] = differences(keys, *visits)
            for rule, policy in zip(RULES, visits, strict=True):
                raw[t, permutation, rule] = policy
                if order == FRESH:
                    for rec in policy["ledger"]:
                        name, rep, arm = rec["key"]
                        journal.append(
                            dict(
                                track=name,
                                replicate=rep,
                                receiver=arm,
                                rule=rule,
                                **{k: v for k, v in rec.items() if k != "key"},
                            )
                        )
            if order == FRESH:
                statistics[t] = d | dict(
                    first=sum(bank[0][k]["finish_ms"] is not None for k in keys),
                    union=sum(any(layer[k]["finish_ms"] for layer in bank.values()) for k in keys),
                    first_steps=sum(charge(bank[0][k]) for k in keys),
                )
        order_stats[permutation] = {n: sum(v[n] for v in by_track.values()) for n in next(iter(by_track.values()))}
    nominal = order_stats["123"]
    nominal["fraction_saved"] = 1 - nominal["filtered_steps"] / nominal["default_steps"]
    waves = {}
    performance = {}
    held = {}
    for rule in RULES:
        visits = [raw[t, "123", rule] for t in tracks]
        held[rule] = {k: v for run in visits for k, v in run["winners"].items()}
        remaining = nominal["cap"]
        waves[rule] = []
        for i in (0, *FRESH):
            wave = {name: sum(r["waves"][i][name] for r in visits) for name in visits[0]["waves"][i]}
            remaining -= wave["spend"]
            waves[rule].append(wave | dict(unused=remaining))
        require(nominal[rule + "_steps"] + remaining == nominal["cap"], "round costs")
        performance[rule] = outcomes(allkeys, bank, held[rule], saved)
    cases = []
    for k in allkeys:
        r = bank[0][k]
        cases.append(
            dict(
                track=k[0],
                replicate=k[1],
                receiver=k[2],
                initial=stage(r),
                T=r["base_ms"],
                receiver_ms=saved[k],
                fresh_action=int(any(actions(bank[i][k]) for i in FRESH)),
                fresh_success=int(any(bank[i][k]["finish_ms"] for i in FRESH)),
                **{f"time_{i}": bank[i][k]["finish_ms"] for i in bank},
                **{p + "_stream": held[p].get(k, (None, None))[0] for p in RULES},
                **{p + "_finish": held[p].get(k, (None, None))[1] for p in RULES},
            )
        )
    grouped = {}
    for group in FIRST:
        vals = [x for x in cases if x["initial"] == group]
        grouped[group] = dict(
            n=len(vals),
            act=sum(x["fresh_action"] for x in vals),
            any_fresh=sum(x["fresh_success"] for x in vals),
            **{p: sum(x[p + "_finish"] is not None for x in vals) for p in RULES},
        )
    totals = {name: sum(t[name] for t in statistics.values()) for name in ("first", "union", "first_steps")}
    totals["measured_all"] = sum(charge(row) for layer in bank.values() for row in layer.values())
    require(
        totals["first"] <= min(nominal[p] for p in RULES) <= max(nominal[p] for p in RULES) <= totals["union"],
        "coverage",
    )
    stats = dict(
        tracks=statistics, totals=totals, orders=order_stats, waves=waves, initial=grouped, outcomes=performance
    )
    return stats, cases, journal, raw


def compare(bank, raw, orders, independent):
    keys = bank[0]
    require({k: reserve(r) for k, r in keys.items()} == independent["reserves"], "independent reserves")
    costs = {k: tuple(charge(bank[i][k]) for i in (0, *FRESH)) for k in keys}
    require(costs == independent["charges"], "independent attempt charges")
    require(set(orders) == set(independent["orders"]), "wrong order set")
    for code, counts in orders.items():
        for rule in RULES:
            check = independent["orders"][code][rule]
            chosen = {k: tuple(i for job, i in raw[k[0], code, rule]["paid"] if job == k) for k in keys}
            require(check["routes"] == chosen, "independent route mismatch")
            held = {
                k: bank[path[-1]][k]["finish_ms"]
                for k, path in chosen.items()
                if bank[path[-1]][k]["finish_ms"] is not None
            }
            require(check["finish_ms"] == held, "independent finish record")
            layouts = {k[0] for k in keys}
            for i, wave in enumerate(check["rounds"]):
                for field, other in (
                    ("visits", "visits"),
                    ("admitted", "passes"),
                    ("finishes", "finishes"),
                    ("spend", "spent"),
                ):
                    expected = sum(raw[track, code, rule]["waves"][i][field] for track in layouts)
                    require(expected == wave[other], "independent round mismatch")
            require(check["budget"] == counts["cap"] and check["spent"] == counts[rule + "_steps"], "independent cost")
            require(check["unused"] == check["budget"] - check["spent"], "independent balance")
            require(
                check["finishes"] == counts[rule] and check["passes"] == len(keys) + counts[rule + "_retries"],
                "independent finish and pass totals",
            )


def mm(n):
    return f"{n / 1e6:.2f}"


def tables(stats):
    main = stats["orders"]["123"]
    all_tracks = dict(main, **stats["totals"])
    row_names = {"default": "Default", "filtered": "Filtered"}
    tracks = [
        [
            ("All" if t == "all" else label(t)),
            d["n"],
            d["first"],
            d["default"],
            d["filtered"],
            d["union"],
            d["default_retries"],
            d["filtered_retries"],
            mm(d["cap"]),
            mm(d["default_steps"]),
            mm(d["filtered_steps"]),
        ]
        for t, d in [*stats["tracks"].items(), ("all", all_tracks)]
    ]
    orders = [
        [
            code,
            r["both"],
            r["default_only"],
            r["filtered_only"],
            r["neither"],
            r["changed_stream"],
            r["changed_time"],
            mm(r["default_steps"]),
            mm(r["filtered_steps"]),
        ]
        for code, r in stats["orders"].items()
    ]
    waves = [
        [row_names[p], i, d["visits"], d["admitted"], d["finishes"], mm(d["spend"]), mm(d["unused"])]
        for p in RULES
        for i, d in enumerate(stats["waves"][p])
    ]
    states = [
        [FIRST[k], row["n"], row["act"], row["any_fresh"], row["default"], row["filtered"]]
        for k, row in stats["initial"].items()
    ]
    return {
        "extra-tracks": (
            ["Track", "N", "First", "D", "F", "Any", "Calls D", "Calls F", "Cap", "Cost D", "Cost F"],
            tracks,
            1,
        ),
        "extra-orders": (
            ["Order", "Both", "D only", "F only", "Neither", "Stream", "Time", "Cost D", "Cost F"],
            orders,
            1,
        ),
        "extra-rounds": (["Rule", "Round", "Visits", "Tried", "Added", "Cost", "Left"], waves, 1),
        "extra-starts": (["Initial", "N", "Act", "Fresh", "D", "F"], states, 1),
    }


def report(stats, display):
    t = {name: md_table(*v) for name, v in display.items()}
    d = stats["orders"]["123"]
    w = stats["outcomes"]
    y = stats["initial"]["first_empty"]
    return f"""# Retrying a pass on the nine further layouts

The [test](retry-criteria.md) followed an exploratory observation on the [original panel](../restarts/commitment.md).
The [stream plan](retries-plan.md) kept all 108 receivers and measured three more guarded search streams per
receiver. Every rule starts with the same eight-second borrowed assignment under the starting guide, taken
from the original crossed experiment. There are 432 attempts including the 108 existing ones.

## Nominal comparison

The default allocation finished {d["default"]} assignments and the filtered allocation {d["filtered"]},
a difference of {d["delta"]:+d} cases out of {d["n"]}.
The fraction of default charges saved was {100 * d["fraction_saved"]:.2f}%.
The number of omitted attempts was {d["omitted"]}. New admissions totalled {d["admitted_instead"]}.
Among {y["n"]} originally empty first decisions, {y["act"]} cases made a move and {y["any_fresh"]} finished
under at least one fresh stream, including those the allocation would skip.

First is the common first count. Default (D) retries cases after a failed search. Filtered (F) requires a
commitment on the initial pass. Both skip exits in fixed playback. Any counts cases finishing on at least
one stream irrespective of admission. Calls count additional attempts. Costs include all initial attempts and
direct checks for observed successes. Cap and both costs are millions of explicit simulation steps. Budgets
remain separate by track.

{t["extra-tracks"]}

The first passes charged {stats["totals"]["first_steps"]:,} steps. The cap summed over tracks was {d["cap"]:,}.
The two schedules used {d["default_steps"]:,} and {d["filtered_steps"]:,} steps. Evaluating every recorded
branch would charge {stats["totals"]["measured_all"]:,}. Generation, external replay and opaque game checks
are additional. Under Default, {w["default"]["beats_start"]} beat T for {w["default"]["gain_start"]} ms
and {w["default"]["beats_receiver"]} beat the receiving solution for {w["default"]["gain_receiver"]} ms.
Filtered gave {w["filtered"]["beats_start"]} and {w["filtered"]["gain_start"]} ms against T,
{w["filtered"]["beats_receiver"]} and {w["filtered"]["gain_receiver"]} ms against the receiver.

## Where did the retries go?

Visits count unsolved assignments still eligible. Tried counts passes admitted with a full reserve.
Added counts first finishes, including initial successes in round zero. Cost and remaining balance sum the
layout accounts in millions of steps.

{t["extra-rounds"]}

Group by first outcome. First and Later indicate an empty initial or later decision. Act and Fresh count
receivers with a new commitment or verified finish in any of the three additional streams. D and F count
retained finishes including the initial pass.

{t["extra-starts"]}

## Sensitivity to the order of draws

These rows reorder the three additional streams across all layouts, retaining the same order of receivers.
The first four counts partition paired outcomes. Stream and Time count changes among joint finishes.
These are alternative allocations on the same measured attempts. No stream order was selected after comparison.

{t["extra-orders"]}

The [case table](../../../../results/research/acg-followup/layouts/retry-cases.csv) includes every measured
time. The [nominal ledger](../../../../results/research/acg-followup/layouts/retry-admissions.csv)
records attempted visits and remaining balances.
The [summary](../../../../results/research/acg-followup/layouts/retry-summary.json)
lists both policies and the order checks. A [separate calculation](retry-independent-review.md)
tests reserves, charges, every scheduled attempt and retained finishes. The additional streams give dependent
measurements on previously used tracks. Performance on new games, tracks and planners is unknown.
"""


def verify(write=False):
    import acg_panel_retry_audit as audit

    bank, saved = panel()
    result, cases, journal, raw = summaries(bank, saved)
    compare(bank, raw, result["orders"], audit.verify("new"))
    result["ledger_sha256"] = {
        k: sha(FOLDER / k / "results.json") for k in ("generation", "qualification", "recovery", "retries")
    }
    tab = tables(result)
    files = {
        FOLDER / "retry-summary.json": json_text(result),
        FOLDER / "retry-admissions.csv": csv_text(journal),
        FOLDER / "retry-cases.csv": csv_text(cases),
        DOCS / "retry-report.md": report(result, tab),
    }
    for name, (fields, rows, _) in tab.items():
        files[TEX / (name + ".tex")] = tex_table("l" + "r" * (len(fields) - 1), fields, rows, True)
    emit(files, write)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    print(verify(p.parse_args().write)["orders"]["123"])
