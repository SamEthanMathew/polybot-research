"""Post-hoc deletion and reallocation after an empty first decision.

Read the four completed trials per receiver. Nominal admission is checked against
the original rule. After a commitment filter the optional deletion calculation
uses the original admission list. Reallocation uses only outcomes observed so far.
"""

import argparse
from collections import Counter
from itertools import permutations

import acg_restart_results as study
import acg_retry_budget as meter
from acg_report_io import DOC, TEX, actions, emit, json_text, label, md_table, require, tex_table

FRESH = (1, 2, 3)


def route(
    order,
    bank,
    *,
    streams=FRESH,
    filter_first=True,
    allowed=None,
    reserve=meter.reserve,
    charge=meter.charge,
    journal=None,
):
    """One layout. The later record is retrieved only after reserving a full call."""
    track = order[0][0]
    require(len(set(order)) == len(order) and all(k[0] == track for k in order), "one visit per key and layout")
    require(sorted(streams) == list(FRESH), "permutation of fresh rounds")
    reserves = {k: reserve(bank[0][k]) for k in order}
    balance = sum(reserves.values())
    active = set(order)
    result, booked = {}, {}
    waves = []
    for index in (0, *streams):
        wave = Counter(visits=0, admitted=0, spend=0, finishes=0)
        for k in order:
            if k not in active or (allowed is not None and (k, index) not in allowed):
                continue
            wave["visits"] += 1
            if journal is not None:
                visit = dict(
                    key=list(k),
                    index=index,
                    balance=balance,
                    reserve=reserves[k],
                    admitted=int(reserves[k] <= balance),
                    cost=0,
                    remaining=balance,
                )
                journal.append(visit)
            if reserves[k] > balance:
                continue
            balance -= reserves[k]
            r = bank[index][k]
            due = charge(r)
            require(0 < due <= reserves[k] == reserve(r), "invalid charged work")
            booked[k, index] = due
            balance += reserves[k] - due
            if journal is not None:
                visit.update(cost=due, remaining=balance)
            wave.update(admitted=1, spend=due, finishes=study.finished(r))
            if study.finished(r):
                result[k] = (index, r["finish_ms"])
            if study.finished(r) or r["terminal"] == "deadline" or (index == 0 and filter_first and not actions(r)):
                active.remove(k)
        waves.append(dict(wave))
    require(waves[0]["admitted"] == len(order), "missing first attempt")
    require(sum(booked.values()) + balance == sum(reserves.values()) and balance >= 0, "layout accounting")
    return booked, result, waves


def changed(a, b):
    return [dict(job=[*k, i], cost=a[k, i]) for k, i in sorted(set(a) - set(b))]


def report(keys, bank, disabled, prior):
    baseline = study.operate(keys, bank, disabled)
    full = route(keys, bank, filter_first=False)
    paid = {(k, i): meter.charge(r) for k, attempts in baseline["attempts"].items() for i, r in attempts}
    require(full[0] == paid, "changed default allocation")
    drop = route(keys, bank, allowed=paid)
    new = route(keys, bank)
    empty = {k for k in keys if not actions(bank[0][k]) and bank[0][k]["terminal"] != "deadline"}
    require(drop[0] == {(k, i): due for (k, i), due in paid.items() if not i or k not in empty}, "deletion rule")
    require(all(not i or k not in empty for k, i in new[0]), "admitted retry without initial action")

    def summary(run):
        calls, successes, waves = run
        return dict(
            passes=len(calls),
            retries=len(calls) - len(keys),
            finishes=len(successes),
            spend=sum(calls.values()),
            unused=baseline["budget"] - sum(calls.values()),
            waves=waves,
            changed_winners=sum(full[1].get(k) != successes.get(k) for k in keys),
            gain_ms=[sum(max(0, prior[k][n] - t) for k, (_, t) in successes.items()) for n in range(3)],
        )

    def variants():
        for order in (keys, keys[::-1]):
            for shift in range(len(keys)):
                yield order[shift:] + order[:shift]

    visit = [len(route(order, bank)[1]) for order in variants()]
    permuted = {"".join(map(str, order)): len(route(keys, bank, streams=order)[1]) for order in permutations(FRESH)}
    return dict(
        n=len(keys),
        first_empty=len(empty),
        cap=baseline["budget"],
        default=summary(full),
        delete=summary(drop),
        reallocate=summary(new),
        removed_from_default=changed(full[0], drop[0]),
        added_after_reallocation=changed(new[0], drop[0]),
        lost_after_reallocation=changed(drop[0], new[0]),
        reallocated_visit_range=[min(visit), max(visit)],
        reallocated_by_stream_order=permuted,
    )


def verify(write=False):
    bank, disabled, stage, prior, hashes, _ = study.load()
    tracks = {
        track: report(sorted([k for k in bank[0] if k[0] == track], key=meter.visit_order), bank, disabled, prior)
        for track in study.TRACKS
    }
    rules = ("default", "delete", "reallocate")
    metric = ("passes", "retries", "finishes", "spend", "unused", "changed_winners")
    total = {p: {k: sum(t[p][k] for t in tracks.values()) for k in metric} for p in rules}
    require(sum(t["n"] for t in tracks.values()) == 244, "partial retry panel")
    require(sum(t["first_empty"] for t in tracks.values()) == 140, "wrong initial failures")
    require(total["default"]["spend"] == 1644939021 and total["default"]["finishes"] == 29, "wrong reference totals")
    require(total["delete"]["changed_winners"] == total["reallocate"]["changed_winners"] == 0, "changed solutions")
    by_stage = Counter()
    for d in tracks.values():
        for entry in d["removed_from_default"]:
            by_stage[stage[tuple(entry["job"][:4])]] += entry["cost"]
    require(set(by_stage) == {"first_action", "first_prediction"}, "dropped another stage")
    visit = [sum(t["reallocated_visit_range"][i] for t in tracks.values()) for i in (0, 1)]
    orders = sum((Counter(t["reallocated_by_stream_order"]) for t in tracks.values()), Counter())
    result = dict(
        input_sha256=hashes,
        total=total,
        tracks=tracks,
        deleted_by_stage=by_stage,
        visit_range=visit,
        stream_order=orders,
    )
    fields = ["Track", "Base", "Drop", "New", "Base cost", "Drop cost", "New cost", "Fin"]
    rows = [
        [
            ("All" if name == "all" else label(name)),
            *[d[p]["retries"] for p in rules],
            *[f"{d[p]['spend'] / 1e6:.2f}" for p in rules],
            d["reallocate"]["finishes"],
        ]
        for name, d in [*tracks.items(), ("all", total)]
    ]
    base, drop, new = (total[p] for p in rules)
    text = f"""# Did retries need an initial move?

This [post-hoc calculation](commitment-check.md) uses the same four streams and direct check charges as
the [original budget study](report.md). We saw the complete original study before choosing this rule.

{md_table(fields, rows)}

Base, Drop and New count retries after all first attempts. Costs are millions of simulator steps
including all first attempts. The same receivers finished on the same streams with the same times
under all three rules (Fin).

Deleting previously admitted retries after an initial empty decision removed
{base["retries"] - drop["retries"]} calls costing {base["spend"] - drop["spend"]:,} steps.
Of those, {by_stage["first_action"]:,} steps were on receivers initially blocked during
the proposal and {by_stage["first_prediction"]:,} on those blocked in the forecast.
This calculation freezes other admissions. Recalculating admissions from the remaining
balance used {new["spend"]:,} steps. It saved {base["spend"] - new["spend"]:,} steps
({100 * (1 - new["spend"] / base["spend"]):.2f}% of all original spending).

With reallocation, independent track-level rotations and reversals gave {visit[0]} to {visit[1]}
finishes. Across the six common orders of fresh streams there were {min(orders.values())}
to {max(orders.values())}. These are alternative counts on the same data. The initial stop is
observable before retrying, but the decision to study this rule used the same outcomes.
See the [ledger](../../../../results/research/acg-followup/restarts/commitment.json) for changes
to the schedule and the accounting at each round. Within a track, gains in ms are ordered
relative to the starting lap, the receiver and the fastest of both solutions and the start.
"""
    emit(
        {
            study.FOLDER / "commitment.json": json_text(result),
            DOC / "restarts/commitment.md": text,
            TEX / "restarts-commitment.tex": tex_table("lrrrrrrr", fields, rows, True),
        },
        write,
    )
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    print(verify(cli.parse_args().write)["total"])
