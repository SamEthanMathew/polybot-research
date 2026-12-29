"""Sensitivity of three block comparisons to the unit of weighting."""

import argparse
from collections import defaultdict
from fractions import Fraction
from statistics import mean

import acg_sharing as s
from acg_report_io import DOC, OUT, TEX, emit, json_text, md_table, read, require, sha, tex_table

PLAN = DOC / "layouts/sharing-weights.md"
PLAN_SHA = "fd9e7ced66d36bd3eb797b17b4fbc2dcbf3ce1b0b49981c24a92886ce88b711f"
CONTRASTS = ("last_minus_first", "low_minus_first", "fast_last_minus_own")
H_LOSSES = ("Tracks", "Pairs", "Any loss", "First alone", "Last alone", "Overlap", "Whole only", "No loss")
H_WEIGHTS = ("Tracks", "Weighting", "Last minus First", "Low minus First", "Fast last minus Own")


def openings(name):
    study = {"old": "placement/switches", "new": "layouts/blocks"}[name]
    doc = read(OUT / study / "results.json")
    require(doc["completed"] and doc["study"] == study, "wrong opening ledger")
    index = {}
    for e in doc["jobs"]:
        r = e["row"]
        job = tuple(e["job"])
        require(e["status"] == "completed" and job[-2:] == (r["receiver"], r["order"]), "incorrect labels")
        if r["receiver"] == "standard":
            key = job[:-2]
            value = (key[0], r["b"], r["prefix_sha256"])
            require(index.setdefault(key, value) == value, "wrong prefix for block order")
    require(len(set(index.values())) == {"old": 7, "new": 19}[name], "prefix coverage")
    return index


def weighted(deltas, groups):
    """Average exact differences in counts per pair, then divide by two for percentages."""
    require(deltas and deltas.keys() == groups.keys(), "incomplete grouping")
    collated = defaultdict(list)
    for k, diff in deltas.items():
        require(len(diff) == 3 and all(type(x) is int and abs(x) <= 2 for x in diff), "not paired differences")
        collated[groups[k]].append(diff)
    result = []
    for j in range(3):
        means = [Fraction(50 * sum(row[j] for row in group), len(group)) for group in collated.values()]
        effect = mean(means)
        # Equivalent direct inverse frequency weights.
        check = sum(Fraction(50 * d[j], len(collated[groups[k]]) * len(collated)) for k, d in deltas.items())
        require(effect == check, "weighting schemes differ")
        result.append(effect)
    return tuple(result)


def split(pairs, groups):
    require(groups.keys() == pairs.keys(), "incomplete opening match")
    deltas = {
        k: (m["last"] - m["first"], m["own_first_min"] - m["first"], m["fast_last"]["finishes"] - m["own"])
        for k, m in pairs.items()
    }
    breakdown = s.distributions(pairs.values())
    require(sum(breakdown.values()) == len(pairs), "loss types must partition all pairs")
    require(breakdown["first_only"] - breakdown["last_only"] == sum(d[0] for d in deltas.values()), "signed loss")
    tracks = {k: k[0] for k in groups}
    equal = {k: k for k in groups}
    results = {
        "Pairs": weighted(deltas, equal),
        "Tracks": weighted(deltas, tracks),
        "Prefixes": weighted(deltas, groups),
    }
    leave_out = {}
    for t in sorted(set(tracks.values())):
        retained = {k: d for k, d in deltas.items() if k[0] != t}
        leave_out[t] = weighted(retained, {k: k for k in retained})
    for name, fn in (("Omit low", min), ("Omit high", max)):
        results[name] = tuple(fn(m[j] for m in leave_out.values()) for j in range(3))
    return breakdown, results, leave_out


def encode(data):
    return {name: dict(zip(CONTRASTS, map(str, group), strict=True)) for name, group in data.items()}


def joint_feasibility(results):
    """Distinguish no lost finish from success on both openings."""
    counts = {
        key: sum(record["none"] == n for record in results.values()) for n, key in enumerate(("neither", "one", "two"))
    }
    require(sum(counts.values()) == len(results), "incomplete successful openings")
    for part in ("both", "first", "last"):
        joint = sum(record[part] == 2 for record in results.values())
        require(
            joint == counts["two"] - sum(record[part + "_conflicts"] for record in results.values()),
            "agreement among pairs with two successful openings",
        )
        counts[part] = joint
    return counts


def panel(name):
    import acg_sharing_audit as check

    inputs, summary = s.evaluate(name)
    results = summary["pairs"]
    if name == "old":
        only = {k for k, v in results.items() if s.distributions([v])["whole_only"]}
        require(len(only) == 3 and {p[0] for p in only} == {"summer-7"}, "location of joint conflicts")
        example = inputs["summer-7", 8, 7].matrix
        wins = [[k for k, v in zip(s.BLOCKS, row, strict=True) if v.finish is not None] for row in example]
        require(wins == [["AA", "AB", "BA"], ["BB"]], "whole-window example")
    require(results == check.verify(name)["pairs"], "different input counts")
    groups = openings(name)
    counts, weights, omit = split(results, groups)
    n = len(results)
    return dict(
        pairs=n,
        tracks=len(omit),
        prefixes=len(set(groups.values())),
        conflicts=counts,
        joint=joint_feasibility(results),
        percentage_points=encode(weights),
        omitted=encode(omit),
    )


def verify(write=False):
    require(sha(PLAN) == PLAN_SHA, "changed weighting plan")
    data, losses, effects, pairs = {}, [], [], []
    for name, key in (("Five", "old"), ("Nine", "new")):
        p = data[name] = panel(key)
        counts = p["conflicts"]
        pairs.append([name, *p["joint"].values()])
        losses.append([name, p["pairs"], p["pairs"] - counts["no_loss"], *counts.values()])
        for mode, entry in p["percentage_points"].items():
            effects.append([name, mode, *(f"{float(Fraction(v)):+.1f}" for v in entry.values())])
    report = f"""# Dependence on repeated openings

This [descriptive check](sharing-weights.md) concerns the starting guide.
Each pair contributes two receivers. There are seven distinct Standard
prefixes by track, cut and inputs on the original panel, and 19 on
the further one. Every contrast is calculated within one panel.

## Can both openings finish?

The first three columns count pairs in which neither, one or both
openings have at least one successful choice. The last three count pairs
in that last group with two finishes when assigning a common whole
window, first block or last block. We can retain the maximum in some
pairs simply because one opening had no successful alternative.

{md_table(["Tracks", "Neither", "One", "Two", "Window", "First", "Last"], pairs)}

## Which parts disagree?

Loss counts pairs for which agreement on a whole eight-second window
reduces the attainable number of finishes by one. Among those pairs,
First alone and Last alone count conflicts confined to that block.
Overlap counts conflicts on both. Whole only means that each position
can be shared separately, but there is no common successful sequence.
No loss includes pairs in which one or both receivers have no successful window.

{md_table(H_LOSSES, losses)}

## Reweighting the contrasts

Differences in percentage points. Last and First allow the other block
to vary by receiver. Low gives both openings their own first block and
takes the worse shared last block for each pair. Fast last instead
takes the faster saved lap's last block, breaking ties for Standard. Own
keeps both assigned blocks own. Each choice permits a new search after
eight seconds. All counts include pre-search exits.

{md_table(H_WEIGHTS, effects, 2)}

The first three rows per panel weight each pair, track or Standard
prefix equally. Within a group all pairs have the same weight. Omit
low and high give the minimum and maximum after excluding one track
at a time and returning to equal pair weights. The omitted track may
differ across columns. These are sensitivity checks on the observed
outcomes. They provide no interval for future layouts. Exact rational
values and every track omission are in the numerical record.
"""
    emit(
        {
            OUT / "layouts/sharing-weights.json": json_text(dict(panels=data, plan_sha256=PLAN_SHA)),
            DOC / "layouts/sharing-weights-report.md": report,
            TEX / "sharing-losses.tex": tex_table("lrrrrrrr", H_LOSSES, losses, True),
            TEX / "sharing-weights.tex": tex_table("llrrr", H_WEIGHTS, effects, True),
        },
        write,
    )
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    for name, entry in verify(parser.parse_args().write).items():
        print(name, entry["conflicts"], entry["percentage_points"])
