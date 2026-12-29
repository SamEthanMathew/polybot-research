"""Sharp total ranges over one representative pair per observed Standard prefix."""

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from math import prod

import acg_ending_report as endings
import acg_fast_report as fast
import acg_recipient as recipients
import acg_streams_results as streams
from acg_report_io import DOC, OUT, emit, json_text, md_table, read, require, sha

NOTE = DOC / "fast/representatives-note.md"
INTENT = "d3ddbe1597525d29a00c4c49b5ab215ea0e3ff928242a44adf12d60c0a55683b"
CONTRASTS = (("last", "first"), ("coin", "first"), ("fast", "first"), ("probe", "fast"))


def limits(groups):
    """The endpoints are attained by independent within-group choices. Also count every selection."""
    require(groups and all(groups), "empty prefix group")
    dist = Counter({0: 1})
    for terms in groups:
        require(all(type(d) in (int, Fraction) and abs(d) <= 2 for d in terms), "invalid finish difference")
        joined = Counter()
        for d, multiplicity in Counter(terms).items():
            for x, count in dist.items():
                joined[x + d] += count * multiplicity
        dist = joined
    n = prod(map(len, groups))
    low, high = sum(map(min, groups)), sum(map(max, groups))
    average = sum(Fraction(sum(g), len(g)) for g in groups)
    require((min(dist), max(dist), dist.total()) == (low, high, n), "incorrect selection bounds")
    require(sum(x * v for x, v in dist.items()) == average * n, "different equal-weight result")
    return dict(low=str(low), high=str(high), mean=str(average), counts={str(v): dist[v] for v in sorted(dist)})


def panel(prefixes, values):
    """Do not pool different stages or different random streams."""
    require(prefixes and prefixes.keys() == values.keys(), "prefix coverage")
    grouped = defaultdict(list)
    once = set()
    for pair, (a, b) in prefixes.items():
        grouped[a].append(pair)
        once.add(b)
    require(len(once) == len(values), "Once prefix repeated")
    result = dict(
        pairs=len(values),
        groups=len(grouped),
        once_also_standard=len(once & grouped.keys()),
        selections=prod(map(len, grouped.values())),
    )
    names = list(next(iter(values.values())))
    require(names and all(list(row) == names for row in values.values()), "different contrasts")
    result["ranges"] = {k: limits([[values[p][k] for p in g] for g in grouped.values()]) for k in names}
    return result


def bits(pair):
    return {
        who: {w: int(t.finish is not None) for w, t in zip(streams.WINDOWS, row, strict=True)}
        for who, row in zip("AB", pair.matrix, strict=True)
    }


def analyse(extra=None):
    panels = recipients.source_panels(extra)
    ids = {
        k: recipients.prefixes(stage, panels[k])
        for k, stage in (("Five", "placement/switches"), ("Nine", "layouts/blocks"), ("R0", "fast/play"))
    }
    overlap, _ = recipients.overlap([ids["Five"], ids["Nine"]], ids["R0"])
    outside = {p: v for p, v in ids["R0"].items() if not any(overlap[p])}
    early = endings.decisions()
    later = {tuple(r["pair"]): r for r in read(OUT / "fast/decisions.json")["choices"]}
    rules = {"Five": early["old"], "Nine": early["new"]}
    results = {}

    def add(name, groups, data, include_other):
        results[name] = panel(groups, data)
        if include_other:
            results[name + " other"] = panel(outside, {p: data[p] for p in outside})

    for k, pairs in panels.items():
        choices = rules.get(k, later)
        require(pairs.keys() == choices.keys(), "incorrect choice ledger")
        data = {}
        for p, pair in pairs.items():
            c = choices[p]
            require(c["fast"] == ("A" if pair.saved[0] <= pair.saved[1] else "B"), "Fast mismatch")
            score = streams.score(bits(pair), c["fast"], c["probe"])
            data[p] = {a + "-" + b: score[a] - score[b] for a, b in CONTRASTS}
        add(k, ids.get(k, ids["R0"]), data, k.startswith("R"))

    if extra is not None:
        fixed = {}
        for p, c in later.items():
            boards = [bits(panels[f"R{k}"][p]) for k in range(4)]
            comparison = streams.compare(boards, c["fast"], c["probe"])
            fixed[p] = {rule: comparison["full"][rule]["margin"] for rule in streams.FIXED}
        add("Fixed", ids["R0"], fixed, True)
    return results


def old_winner_margins(pairs):
    """Against round-specific First, let one fixed R0 winner face its own worst round."""
    require(len(pairs) == 4, "missing transfer round")
    trials = [bits(pair) for pair in pairs]
    # Only ceilings matter here. Both policy placeholders are unused.
    rows = [streams.score(b, "A", "A") for b in trials]
    worst = {j: min(row["n_last"][j] - row["first"] for row in rows) for j in rows[0]["winners_last"]}
    low = min(worst.values())
    check = [recipients.transfer(pairs[0], pair) for pair in pairs]
    require(low == min(v["last_low"] - v["first"] for v in check), "adverse transfer")
    unrestricted = streams.guarantee(rows, range(4), "last", {})["margin"]
    high = max(worst.values())
    require(low <= high <= unrestricted, "constrained tie margin")
    return low, high, unrestricted


def transfer_check(extra):
    """Additional after-outcome comparison. Keep any Last maximiser from R0 against a fresh First."""
    panels = recipients.source_panels(extra)
    ids = recipients.prefixes("fast/play", panels["R0"])
    rows = {}
    for k in range(4):
        key = "R" + str(k)
        moves = {p: recipients.transfer(panels["R0"][p], pair) for p, pair in panels[key].items()}
        diff = {p: {"margin": v["last_low"] - v["first"]} for p, v in moves.items()}
        out = panel(ids, diff)
        for field in ("first", "last_low", "last_high"):
            out[field] = sum(v[field] for v in moves.values())
        out["gap"] = out["last_low"] - out["first"]
        require(out["gap"] == sum(row["margin"] for row in diff.values()), "wrong retained margin")
        rows[key] = out
    ties = [old_winner_margins([panels[f"R{k}"][p] for k in range(4)]) for p in ids]
    margins = {
        kind: dict(total=sum(group), histogram=[group.count(v) for v in range(-2, 3)])
        for kind, group in zip(("worst", "best", "all_assignments"), zip(*ties, strict=True), strict=True)
    }
    margins["lost_by_restricting"] = sum(top - high for low, high, top in ties)
    return rows, margins


def span(r):
    def show(key):
        v = Fraction(r[key])
        return f"{float(v):+g}" if v else "0"

    return show("low") + " to " + show("high")


def table(results, carried, margins):
    rows = []
    for key, sample in results.items():
        rows.append(
            [key, sample["pairs"], sample["groups"], sample["selections"], *map(span, sample["ranges"].values())]
        )
    fixed = rows[-2:]
    retained = [
        [key, v["last_low"], v["last_high"], v["first"], v["gap"], span(v["ranges"]["margin"])]
        for key, v in carried.items()
    ]
    adversity = [
        [name, *margins[option]["histogram"], margins[option]["total"]]
        for name, option in (("Worst tie", "worst"), ("Best tie", "best"), ("Any Last", "all_assignments"))
    ]
    identifiers = ("Set", "Pairs", "Prefixes", "Selections")
    return (
        "# What if each Standard opening counted once?\n\n"
        "Take [one pair per Standard prefix](representatives-note.md), separately within each row. "
        "Identify an opening by track, cut tick and digest of the controls. R0 is the first Fastest "
        "round. Other restricts it and the repeats to pairs with neither prefix seen on Five or Nine. "
        "The number of selections is the product of the group sizes.\n\n"
        + md_table((*identifiers, "Last − First", "Coin − First", "Fast − First", "Probe − Fast"), rows[:-2])
        + "\n\nThe units are extra finishes across the selected pairs. Coin gives its exact expectation. "
        "Within each column, add the smallest difference from each group to attain the lower endpoint. "
        "Taking each largest difference attains the upper endpoint. Every selection lies inside. "
        "Different endpoints can use different selections, even within a row.\n\n"
        "## One assignment over four rounds\n\n"
        "For the [fixed choices](streams-plan.md), compute each pair's margin first. This holds the pair "
        "fixed through all four rounds. Last, Fast and Probe face an adaptive First. First faces an adaptive Last. "
        "Take one pair per Standard prefix as before.\n\n"
        + md_table((*identifiers, *[s.title() for s in streams.FIXED]), fixed)
        + "\n\n## Reusing the original winners against a new search\n\n"
        "After seeing the new results we compared the [tie bounds](recipient-report.md) to a stronger opponent. "
        "Let the First choice adapt to the new round and require Last to use a maximiser from round 0. "
        "Low and high are totals for Last across 69 pairs. The gap subtracts the new First maximum from Last low. "
        "The final column ranges this gap over one pair per Standard opening, keeping the worst original "
        "tie choices in the given round. Each round can use different extremes.\n\n"
        + md_table(("Round", "Last low", "Last high", "First", "Gap", "One per prefix"), retained)
        + "\n\nIf each pair can face a different adverse round the lower bound changes. For each round-0 "
        "Last winner, take its smallest difference against First over the four rounds. Choose the worst or "
        "best of those margins within each pair. Any Last is the planned maximum over all assignments. "
        "The two checks restricted to round-0 winners were added after inspecting the repeats. "
        "These counts use all 69 pairs.\n\n"
        + md_table(("Assignment", "−2", "−1", "0", "+1", "+2", "Sum"), adversity)
        + "\n\nThese are descriptive selection ranges on the observed tracks. "
        "The counts of selections are combinatorial. They do not quantify uncertainty on new tracks or make "
        "the chosen pairs independent. The [numerical record](../../../../results/research/acg-followup/fast/"
        "representatives.json) gives each attainable total and how many selections attain it. Its mean over all "
        "selections gives each Standard group equal weight.\n"
    )


def verify(write=False):
    require(sha(NOTE) == INTENT, "changed scope of prefix sensitivity")
    extra = fast.index(read(OUT / "fast/streams/results.json"))
    results = analyse(extra)
    carried, margins = transfer_check(extra)
    emit(
        {
            OUT / "fast/representatives.json": json_text(
                dict(note_sha256=INTENT, sets=results, post_hoc=carried, adverse_ties=margins)
            ),
            DOC / "fast/representatives-report.md": table(results, carried, margins),
        },
        write,
    )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    result = verify(parser.parse_args().write)
    for key, row in result.items():
        print(key, row["groups"], *map(span, row["ranges"].values()))
