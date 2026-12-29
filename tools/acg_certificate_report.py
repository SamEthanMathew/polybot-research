"""Retrospective search orders for two four-second blocks, from fully measured tables."""

import argparse
from fractions import Fraction

import acg_certificate as study
import acg_recipient as source
from acg_report_io import DOC, OUT, TEX, csv_text, emit, json_text, md_table, read, require, sha, tex_table

NOTE = DOC / "layouts/certificate-note.md"
NOTE_SHA = "dc30eb2e00c9703bddefdb4c075ba481224a9ae1059da295af453bcc9e1f6b63"
RESULTS = OUT / "layouts"
WORK = ("Set", "Block", "Yes", "No", "Trials", "Yes cost", "No cost", "Share (%)", "Mean", "Random")
LIMITS = ("Set", "A/B", "Speed", "Same", "Worst", "Pairs", "Trials", "Select", "Equal")


def totals(records, slot):
    rows = [r for r in records if r["slot"] == slot]
    by_decision = {}
    for name, chosen in (("yes", 1), ("no", 0)):
        part = [r for r in rows if r["yes"] == chosen]
        by_decision[name] = {
            "n": len(part),
            "trials": sum(r["trials_main"] for r in part),
            "cost": sum(r["cost_main"] for r in part),
            "sum_trials": sum(r["trials_sum"] for r in part),
            "sum_cost": sum(r["cost_sum"] for r in part),
        }
    return {
        **by_decision,
        "full": sum(r["complete"] for r in rows),
        "mean": {unit: str(Fraction(sum(r[unit + "_main"] for r in rows), len(rows))) for unit in study.UNITS},
        "random": {unit: str(Fraction(sum(r[unit + "_sum"] for r in rows), 128 * len(rows))) for unit in study.UNITS},
    }


def summary(name, orders, detail):
    data = {s: totals(detail, s) for s in study.SLOTS}
    by_step = orders["cost"]
    group = by_step["prefixes"]
    limits = [
        name,
        by_step["ab"]["dominates"],
        by_step["speed"]["dominates"],
        by_step["speed"]["diagonal"],
        by_step["speed"]["low"],
        by_step["bounds"]["lower"]["low"],
        orders["trials"]["speed"]["dominates"],
        group["min_selected"],
        f"{100 * float(Fraction(group['min_equal'])):.2f}",
    ]
    rows = []
    for s, record in data.items():
        yes, no = record["yes"], record["no"]
        rows.append(
            [
                name,
                s,
                yes["n"],
                no["n"],
                yes["trials"] + no["trials"],
                f"{yes['cost'] / 1e6:,.2f}",
                f"{no['cost'] / 1e6:,.2f}",
                f"{100 * (yes['cost'] + no['cost']) / record['full']:.1f}",
                f"{float(Fraction(record['mean']['cost'])) / 1e6:.2f}",
                f"{float(Fraction(record['random']['cost'])) / 1e6:.2f}",
            ]
        )
    return rows, limits, dict(**data, orders=orders)


def ranges(result, unit):
    rows = []
    for name, info in result.items():
        item = info["orders"][unit]
        x, y = item["bounds"]["main"], item["bounds"]["uniform"]
        rows.append(
            [
                name,
                x["low"],
                x["high"],
                str(Fraction(y["low"], 128)),
                str(Fraction(y["high"], 128)),
                item["bounds"]["lower"]["low"],
                item["bounds"]["upper"]["high"],
                item["ab"]["low"],
                item["speed"]["low"],
            ]
        )
    return md_table(("Set", "Low", "High", "U low", "U high", "Loose min", "Loose max", "A/B min", "Speed min"), rows)


def report(work, limits, result):
    rows = []
    weights = []
    for name, info in result.items():
        row = [name]
        for grouping in ("tracks", "prefixes"):
            group = info["orders"]["weighted"][grouping]
            row.extend([group["n"], group["dominates"], f"{100 * float(Fraction(group['worst'])):.2f}"])
        weights.append(row)
        for slot in study.SLOTS:
            s = info[slot]
            rows.append(
                [
                    name,
                    slot,
                    s["yes"]["trials"],
                    s["no"]["trials"],
                    f"{float(Fraction(s['mean']['trials'])):.3f}",
                    f"{float(Fraction(s['random']['trials'])):.3f}",
                    s["yes"]["cost"] + s["no"]["cost"],
                    s["full"],
                ]
            )
    return f"""# Finding out whether a common block works

The [ordered search calculation](certificate-note.md) is retrospective. All the outcomes from
the six two-block sets were already known. This analysis changes no simulator job, limit or
trial order. It reconstructs an ordered procedure by looking up queries in recorded tables,
assuming that calling them in this order or omitting a query leaves later outcomes unchanged.
Only the fact and cost of an attempted finish are revealed. All searches use the starting guide.
R0 through R3 share the same 69 pairs.

## Deciding the question

Can both openings finish with one common supplier for the specified four seconds?
Try the faster saved lap as supplier first, breaking ties in favour of A. Test the recipient
before the donor. Try the opening's own inputs in the free block first, the other lap's only
on failure. Stop a supplier at the first opening for which neither trial succeeds. Stop the
search at the first supplier for which both openings finish. If necessary try the opposite
supplier with the same procedure. A negative decision rules out a joint success only among
the eight measured trials. A positive decision need not minimise either finish time.

{md_table(WORK, work, left=2)}

Yes and No count pairs. Trials counts queries through the decision. Yes cost and No cost sum
the work used in each case, including all failed queries. Share divides the combined cost by
the cost of testing every window on both openings. Mean and Random give work per pair under
the stated order and uniform order. Costs here are in millions of steps. In the next table
the two work totals are exact simulator steps with direct checks. Each trial costs its
measured steps for traces, playback and replanning plus T + 3F on a finish at F. Verifier
internals, extra runtimes, original solutions and scheduling overhead are outside the charge.

{md_table(("Set", "Share", "Yes trials", "No trials", "Mean trials", "Random trials", "Steps", "Full"), rows, left=2)}

The [per-pair file](../../../../results/research/acg-followup/layouts/certificate-queries.csv)
gives each trace in query order. B/BA- means a failed attempt on B with B's first block and
A's second. A plus marks success. The columns ending in sum count work over all 128 orders.
Min and max allow choosing a different order for each pair.

For arbitrary binary cell outcomes, a positive certificate consists of one success on each
opening with the same shared supplier. For a negative certificate each supplier needs an
opening on which both queries failed. With fewer observations the missing entries might
allow the opposite answer. The cheapest positive or negative certificate prices only the
necessary cells. A suitable order attains it but may need to know the answers first.

## Applying one order to a whole set

The 128 orders use seven bits. The first chooses which shared supplier to try first.
The next two set the order of openings for shared suppliers 0 and 1. The last four set the
first free supplier for each (shared supplier, opening) in lexicographic order. The binary
index counts from 0 with the first decision as the high bit. Unreached choices still count.

We first checked the stated order, uniform order and the wider range allowing the order to
change on every pair. After seeing those results we fixed one order across pairs for each
constraint, comparing all 128 by 128 combinations. Number the two openings and their recorded
suppliers by A and B, or by faster and slower saved times (Speed, A first on a tie). The
chosen initial policy uses Speed bits 0100101. Use the same convention for both restrictions.
An order receives no information about which queries would succeed before trying them.

{md_table(LIMITS, limits)}

A/B and Speed count combinations out of 16,384 in which Last finds at least as many pairs
as First at **every** per-pair step cap. Same counts the 128 comparisons using identical
Speed orders. Worst is the minimum Last minus First count across all caps and all fixed
Speed combinations. Pairs permits the most expensive Last order and cheapest First order on
every pair. Trials repeats the Speed count at every cap on the number of queries instead.
Select gives the smallest count difference across caps and selections of one pair per
Standard prefix under the stated policy. Equal gives the minimum percentage point difference
if each prefix gets equal weight. These changes of weights also followed the original analysis.

### Fixed orders with equal group weights

{md_table(("Set", "Tracks", "Orders T", "Low T", "Prefixes", "Orders P", "Low P"), weights)}

This further check followed the equal-pair result. Give each track or Standard prefix the
same weight, then distribute it equally among its pairs. Orders counts the qualifying Speed
combinations out of 16,384 over all step caps. Low gives the smallest weighted difference
in percentage points at any step cap across all combinations. Groups with no double success
remain in the denominator. The strict comparisons use exact weights before rounding.

### Range across integer step allowances

{ranges(result, "cost")}

### Range across query allowances

{ranges(result, "trials")}

Low and High use the stated policy. U uses the uniform mean over all orders. Loose compares
arbitrarily different orders on every pair. The last two minima fix one order per constraint
and panel. Only successes completed within the cap count. Each pair gets a fresh allowance.
Finding one finish, exhausting the cap and returning a negative decision all give zero credit.

The [curves](../../../../results/research/acg-followup/layouts/certificate-caps.csv) contain
every breakpoint, including cap zero. The uniform entries are integer numerators over 128.
Columns ending in min and max use each pair's least and greatest work, respectively.
The numeric [summary](../../../../results/research/acg-followup/layouts/certificate-summary.json)
gives exact means, reversal intervals and order witnesses. Costs alone cannot show elapsed
time or prove that sharing is useful when both original solutions are available.

## Independent checks

One program enumerates the orders, recording only queried cells, and sweeps the cap
breakpoints. A separate program combines the cost distributions at the three levels of
the decision tree. It compares fixed orders by sorting the positive costs. For every rank
reached by First, Last must reach at least that rank at the same or a smaller cost. This
is equivalent to the count comparison at every cap. A third check uses the earlier
[minimum costs](sharing-work-report.md) on successes with full knowledge of the table.
"""


def compute():
    require(sha(NOTE) == NOTE_SHA, "changed design note")
    panels = source.source_panels(source.fast.index(read(source.HERE / "streams/results.json")))
    require({name: len(p) for name, p in panels.items()} == study.PANELS, "cohorts changed")
    prefixes = {
        name: source.prefixes(phase, panels[name])
        for name, phase in (("Five", "placement/switches"), ("Nine", "layouts/blocks"), ("R0", "fast/play"))
    }
    cases, cap_rows, work, limits, results = [], [], [], [], {}
    for name, pairs in panels.items():
        records, fronts, orders = study.panel(name, pairs, prefixes.get(name, prefixes["R0"]))
        charges, envelope, result = summary(name, orders, records)
        results[name] = result
        work.extend(charges)
        limits.append(envelope)
        cases.extend(records)
        cap_rows.extend(fronts)
    table_header = [v.replace("%", r"\%") for v in WORK]
    files = {
        RESULTS / "certificate-queries.csv": csv_text(cases),
        RESULTS / "certificate-caps.csv": csv_text(cap_rows),
        RESULTS / "certificate-summary.json": json_text(results),
        TEX / "certificate-orders.tex": tex_table("llrrrrrrrr", table_header, work, small=True),
        TEX / "certificate-caps.tex": tex_table("lrrrrrrrr", LIMITS, limits, small=True),
        DOC / "layouts/certificate-report.md": report(work, limits, results),
    }
    return files, results


def verify(write=False):
    files, results = compute()
    emit(files, write)
    return results


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    result = verify(cli.parse_args().write)
    print("Compared all 128 orders on each of", 2 * sum(study.PANELS.values()), "binary decisions.")
