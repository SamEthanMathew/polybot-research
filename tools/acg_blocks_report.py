"""Compare both placements with earlier whole windows at the same assigned release."""

import argparse
from collections import Counter

import acg_blocks_audit as audit
from acg_incumbent_choices import FOLDER, ledger
from acg_report_io import DOC, TEX, csv_text, emit, label, md_table, require, tex_table

ARMS = ("OO", "OB", "BO", "BB")
CELLS = ("both", "OB_only", "BO_only", "neither")


def cases(stats):
    locked = ledger("recovery")
    mixed = ledger("blocks")
    keys = sorted({job[:3] for job in mixed})
    rows = []
    for key in keys:
        raw = {"OO": locked[*key, "own", 8000, "source"]["row"], "BB": locked[*key, "exchange", 8000, "source"]["row"]}
        raw.update({arm: mixed[*key, arm]["row"] for arm in ("OB", "BO")})
        t, rep, r = key
        data = dict(track=t, replicate=rep, receiver=r, b=raw["OB"]["b"], T=raw["OB"]["base_ms"])
        data["early_changes"], data["late_changes"] = raw["OB"]["between_tape_changes"]
        for arm in ARMS:
            v = raw[arm]
            data[arm + "_stage"] = audit.stage(v)
            data[arm + "_finish"] = v["finish_ms"]
            data[arm + "_steps"] = v["ticks"]
            if arm in ("OB", "BO"):
                data[arm + "_borrowed"] = v["actual_borrowed_ticks"]
                data[arm + "_changed"] = v["actual_changed_ticks"]
        data["outcomes"] = "".join(str(int(raw[arm]["finish_ms"] is not None)) for arm in ARMS)
        rows.append(data)
    patterns = Counter(row["outcomes"] for row in rows)
    require(tuple(stats["pattern_order"]) == ARMS and sum(stats["patterns"].values()) == len(rows) == 108, "case order")
    require(all(patterns[k] == v for k, v in stats["patterns"].items()), "outcome cross-check")
    return rows


def paired(name, x):
    a, b, c, d = [x[k] for k in CELLS]
    require(a + b + c + d == x["n"] and a + b == x["OB"] and a + c == x["BO"], "paired counts")
    gap = "---" if not x["n"] else f"{x['difference_pp']:+.1f}"
    return [name, x["n"], x["OB"], x["BO"], a, b, c, d, gap]


def tables(s):
    parts = s["sensitivity"]
    header = ["Group", "N", "OB", "BO", "Both", "OB only", "BO only", "Neither", "Gap"]
    mix = [
        paired("All", s["same_prefix"]),
        *[paired(r.title(), v["same_prefix"]) for r, v in s["by_direction"].items()],
        paired("Early cut", parts["b_at_most_2s"]),
        paired("Both changed", parts["both_blocks_changed"]),
        paired("More late", parts["changed_counts"]["more_late"]),
        paired("Equal", parts["changed_counts"]["equal"]),
        paired("More early", parts["changed_counts"]["more_early"]),
        paired("Full borrowed", parts["both_borrowed_4s_realized"]),
        paired("Full window", parts["post_hoc_both_play_all_8s"]["same_prefix"]),
        paired("Same tape", s["same_scheduled_mixture"]),
    ]
    orders = []
    exposure = []
    for arm in ARMS:
        d = s["by_order"][arm]
        v = d["stages"]
        g = d["gains"]
        orders.append(
            [
                arm,
                v["deadline"],
                v["first_empty"],
                v["later_empty"],
                v["limit"],
                d["finishes"],
                g["source"]["improved"],
                g["incumbent"]["improved"],
                g["incumbent"]["sum_ms"],
                g["best_restart"]["improved"],
                f"{d['work']['search'] / 1e6:.2f}",
            ]
        )
        if arm in ("OB", "BO"):
            q = d["exposure"]
            b, c = q["actual_borrowed"], q["actual_changed"]
            exposure.append(
                [
                    arm,
                    b["full"],
                    b["minimum"],
                    b["median"],
                    f"{b['total']:,}",
                    c["zero"],
                    c["minimum"],
                    c["median"],
                    c["maximum"],
                    f"{c['total']:,}",
                ]
            )
    return {
        "blocks-paired": (header, mix),
        "blocks-orders": (["Order", "Exit", "First", "Later", "Limit", "Fin", "T", "I", "ms", "Best", "Steps"], orders),
        "blocks-exposure": (
            ["Order", "Full", "Min", "Median", "Total", "Same", "Min", "Median", "Max", "Total"],
            exposure,
        ),
    }


def report(s, tables):
    display = {k: md_table(*v) for k, v in tables.items()}
    raw = s["same_prefix"]
    full = s["sensitivity"]["post_hoc_both_play_all_8s"]["same_scheduled_mixture"]
    tracks = []
    for k, d in s["by_track"].items():
        a = paired(label(k), d["same_prefix"])
        tracks.append([*a[:2], d["finish_counts"]["OO"], *a[2:4], d["finish_counts"]["BB"], *a[4:]])
    signs = s["pair_signs"]
    work = s["mixed_work"]
    p = s["sensitivity"]
    lo, hi = p["leave_one_layout_out_range_pp"]
    return f"""# Moving the borrowed block to the other half on nine further tracks

This [follow-up](blocks-plan.md) used all 108 receivers from the [additional panel](protocol.md).
The earlier five-track comparison motivated this analysis. The final handoff is scheduled for
b + 8 seconds in each condition. O means own and B borrowed, four seconds at a time.
OB borrows late. BO borrows early. Each block uses its original ticks.

## Paired outcomes

The late minus early difference was {raw["difference_pp"]:+.2f} percentage points.
Summing across both receivers within each of 54 pairs, late produced more finishes in
{signs["OB_higher"]}, early produced more in {signs["BO_higher"]} and {signs["ties"]} tied.
Equal track weights gave {p["equal_layout_pp"]:+.2f} points. Leaving out one track at a time
gave {lo:+.2f} to {hi:+.2f}. Weighting the {p["distinct_standard_prefixes"]} track-specific
Standard prefix groups equally gave {p["equal_standard_prefix_pp"]:+.2f} points.

{md_table(["Track", "N", "OO", "OB", "BO", "BB", "Both", "OB only", "BO only", "Neither", "Gap"], tracks)}

In every row Both through Neither partition outcomes of the two mixed orders. The first
two columns of finish counts in the next table refer to these orders. They sum across
the same receivers except in the last row. Same tape holds the scheduled mixture fixed
and switches receivers. Early cut retains openings of one or two seconds. Both changed
requires some difference in each block. The next three groups compare changed tick counts.
Full borrowed requires playing all borrowed ticks in both conditions. Full window requires
all eight seconds in both at a fixed receiver. Instead holding the planned tape fixed
and requiring complete playback on both receivers gives {full["OB"]} and {full["BO"]}
finishes in a different group of {full["n"]} comparisons. These restrictions are post hoc.

{display["blocks-paired"]}

## Costs and exposure

Exit is a playback stop. First and Later identify empty pools. Limit indicates a final timeout.
Fin counts all verified finishes. T counts improvements over the starting time. I and ms
give the count and summed improvement over the best compatible prior lap. Best permits
restarting and compares with all three earlier laps. Steps are millions of search ticks.

{display["blocks-orders"]}

Full counts receivers executing 4,000 borrowed ticks. The next three columns describe
borrowed ticks. Same counts receivers executing no changed tick and the final four columns
summarize ticks actually changed relative to own playback. The full sensitivity and all
16 patterns of the four outcomes are in the
[summary](../../../../results/research/acg-followup/layouts/blocks/summary.json).

{display["blocks-exposure"]}

Collecting the 216 new attempts cost {work["search"]:,} steps plus {work["direct_checks"]:,}
direct replay steps and {work["verifier_calls"]} verifier calls. The number of successful recordings
with a strict checkpoint violation was {work["strict_violations_in_finished_jobs"]}. OO and BB are
reused outcomes from the same generation pairs. The fixed schedule does not hold the actual
keys, road geometry, intermediate states or compute costs constant.

See [the 108 receivers](../../../../results/research/acg-followup/layouts/block-cases.csv)
for stages, charges and the four outcome bits in OO, OB, BO, BB order.
"""


def verify(write=False):
    s = audit.verify()
    data = cases(s)
    tab = tables(s)
    out = {
        DOC / "layouts/blocks-report.md": report(s, tab),
        FOLDER / "block-cases.csv": csv_text(data),
    }
    for name, (heads, rows) in tab.items():
        out[TEX / (name + ".tex")] = tex_table("l" + "r" * (len(heads) - 1), heads, rows, True)
    emit(out, write)
    return s


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    print(verify(p.parse_args().write)["same_prefix"])
