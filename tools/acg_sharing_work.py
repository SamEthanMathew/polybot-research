"""Minimum work for two finishes, with the same cap per pair and free hindsight."""

import argparse
from collections import Counter
from fractions import Fraction
from itertools import product

import acg_sharing as study
from acg_report_io import DOC, OUT, TEX, csv_text, emit, json_text, md_table, read, require, sha, tex_table

PLAN = DOC / "layouts/sharing-work-plan.md"
PLAN_SHA = "b057f0aee9ba70312f786aa09844fc54463651586492aabc808c8d0ecd1e7ab2"
KEYS = ("free", "first", "last", "both")
COORD = dict(free=(), first=(0,), last=(1,), both=(0, 1))


def charge(t, trial):
    """Same logical accounting on the two successful branches within a panel."""
    require(type(t) is int and t > 0 and type(trial.ticks) is int and trial.ticks > 0, "invalid measured work")
    f = trial.finish
    require(f is None or (type(f) is int and 0 < f <= t + 300), "invalid time")
    return trial.ticks + (0 if f is None else t + 3 * f)


def minimum(pair, coord):
    rows = []
    for row in pair.matrix:
        choices = {}
        for window, trial in zip(study.BLOCKS, row, strict=True):
            cost = charge(pair.base, trial)
            if trial.finish is not None:
                key = tuple(window[i] for i in coord)
                choices[key] = min(choices.get(key, cost), cost)
        rows.append(choices)
    a, b = rows
    return min((a[k] + b[k] for k in a.keys() & b.keys()), default=None)


def enumerate_work(pair):
    """Evaluate all possible assignments directly using indices in absolute donor order."""
    candidates = {k: [] for k in KEYS}
    for i, j in product(range(4), repeat=2):
        a, b = pair.matrix[0][i], pair.matrix[1][j]
        if a.finish is None or b.finish is None:
            continue
        amount = a.ticks + b.ticks + 2 * pair.base + 3 * (a.finish + b.finish)
        candidates["free"].append(amount)
        if i // 2 == j // 2:
            candidates["first"].append(amount)
        if i % 2 == j % 2:
            candidates["last"].append(amount)
        if i == j:
            candidates["both"].append(amount)
    return {k: min(v, default=None) for k, v in candidates.items()}


def charges(pair):
    best = {k: minimum(pair, v) for k, v in COORD.items()}
    require(best == enumerate_work(pair), "minimum disagrees with direct enumeration")
    results = study.analyse(pair)
    for key in KEYS:
        require(
            (best[key] is not None) == (results["none" if key == "free" else key] == 2),
            "inconsistent uncapped feasibility",
        )
    for key in ("first", "last"):
        if best[key] is not None:
            require(best["free"] <= best[key], "cost fell after restricting choices")
        if best["both"] is not None:
            require(best[key] <= best["both"], "joint constraint costs less than individual one")
    return best


def selected(pair, picks, probe_steps):
    require(type(probe_steps) is int and probe_steps > 0, "unmeasured probes")
    best = charges(pair)
    for key in ("own", "fast", "probe"):
        if key == "own":
            windows = ("AA", "BB")
        else:
            donor = picks[key]
            require(donor in ("A", "B"), "unknown donor")
            windows = ("A" + donor, "B" + donor)
        result = study.policy(pair, windows)
        spend = result["steps"] + result["replay"] + (probe_steps if key == "probe" else 0)
        success = result["finishes"] == 2
        best[key + "_charge"] = spend
        best[key + "_joint"] = int(success)
        if success:
            compare = best["free" if key == "own" else "last"]
            require(compare is not None and compare <= spend, "rule below its minimum cost")
    return best


def profile(rows, relative):
    """Compute complete step functions. A blank end denotes an unbounded interval."""
    events = {Fraction(0): Counter()}
    for r in rows:
        divisor = r["free"] if relative else 1
        for k in KEYS:
            if r[k] is not None:
                require(divisor is not None and 0 < divisor <= r[k], "invalid ratio")
                events.setdefault(Fraction(r[k], divisor), Counter())[k] += 1
    points = sorted(events)
    totals = Counter()
    out, reversals = [], []
    for cap, next_cap in zip(points, points[1:] + [None], strict=True):
        totals.update(events[cap])
        first, last = totals["first"], totals["last"]
        delta = last - first
        require(totals["both"] <= min(first, last) <= max(first, last) <= totals["free"], "inconsistent cost profile")
        end = None if next_cap is None else str(next_cap)
        out.append(dict(start=str(cap), end=end, **{k: totals[k] for k in KEYS}, difference=delta))
        if delta < 0:
            if reversals and reversals[-1]["end"] == str(cap):
                reversals[-1]["end"] = end
            else:
                reversals.append(dict(start=str(cap), end=end))
    gaps = [point["difference"] for point in out]
    return dict(minimum=min(gaps), maximum=max(gaps), first_ahead=reversals), out


def comparisons(rows):
    n = len(rows)
    unrestricted = {k: sum(r[k] is not None for r in rows) for k in KEYS}
    no_premium = {k: sum(r[k] is not None and r[k] == r["free"] for r in rows) for k in KEYS}
    own = {k: sum(r[k] is not None and r[k] <= r["own_charge"] for r in rows) for k in KEYS}
    common = [r for r in rows if r["first"] is not None and r["last"] is not None]
    split = dict(
        neither=n - unrestricted["first"] - unrestricted["last"] + len(common),
        first_only=unrestricted["first"] - len(common),
        last_only=unrestricted["last"] - len(common),
        cheaper_first=sum(r["first"] < r["last"] for r in common),
        equal=sum(r["first"] == r["last"] for r in common),
        cheaper_last=sum(r["last"] < r["first"] for r in common),
    )
    require(sum(split.values()) == n and min(split.values()) >= 0, "pair partition")
    rules = {}
    for rule in ("fast", "probe"):
        won = [r for r in rows if r[rule + "_joint"]]
        fail = sum(r["first"] is None for r in won)
        dearer = sum(r["first"] is not None and r["first"] > r[rule + "_charge"] for r in won)
        rules[rule] = dict(joint=len(won), impossible=fail, dearer=dearer, within=len(won) - fail - dearer)
    data = dict(
        pairs=n,
        unrestricted=unrestricted,
        no_premium=no_premium,
        own_cap=own,
        own_joint=sum(r["own_joint"] for r in rows),
        split=split,
        rules=rules,
    )
    curves = []
    for kind in ("steps", "multiple"):
        data[kind], v = profile(rows, kind == "multiple")
        require(all(v[-1][k] == unrestricted[k] for k in KEYS), "incomplete curve")
        if kind == "multiple":
            require(
                all(max(pt[k] for pt in v if Fraction(pt["start"]) <= 1) == no_premium[k] for k in KEYS),
                "wrong zero-premium counts",
            )
        curves.extend(dict(scale=kind, **r) for r in v)
    return data, curves


def earlier():
    import acg_ending_report as ending

    choices = ending.decisions()
    for panel, k in (("Five", "old"), ("Nine", "new")):
        pairs, _ = study.evaluate(k)
        decisions = choices[k]
        require(pairs.keys() == decisions.keys(), "decisions for wrong pairs")
        result = {}
        for p, pair in pairs.items():
            v = decisions[p]
            result[p] = selected(pair, v, 2 * (v["cut"] + 8000))
        yield panel, result


def repeated():
    import acg_fast_report as fast

    generation, qualification, probes, play = (
        fast.index(read(fast.FOLDER / k / "results.json")) for k in ("generation", "qualification", "probes", "play")
    )
    decisions = {tuple(r["pair"]): r for r in read(fast.FOLDER / "decisions.json")["choices"]}
    keep = {p: r["qualification"] for p, r in qualification.items() if r["qualification"]["eligible"]}
    require(keep.keys() == decisions.keys() and len(play) == 8 * len(keep) == 4 * len(probes), "fastest pairs")
    result = {}
    for p, q in keep.items():
        pair = fast.matrix(p, fast.selection(p, q, generation), play)
        probe_steps = sum(probes[*p, a]["row"]["ticks"] for a in study.RECEIVERS)
        result[p] = selected(pair, decisions[p], probe_steps)
    return "Fastest", result


FIELDS = {
    "share-work": (
        "Set",
        "Pairs",
        "Free",
        "First",
        "Last",
        "Both",
        "F only",
        "L only",
        "Neither",
        "F less",
        "Tie",
        "L less",
    ),
    "share-caps": ("Set", "Free F", "Free L", "Own wins", "Own F", "Own L", "Min", "Max", "Rel. min", "Rel. max"),
    "share-rule": ("Set", "Rule", "Pairs", "Won both", "Impossible", "Dearer", "Within"),
}


def tabulate(panel, d, tables):
    n, unrestricted, split = d["pairs"], d["unrestricted"], d["split"]
    tables["share-work"].append(
        [
            panel,
            n,
            *(unrestricted[k] for k in KEYS),
            split["first_only"],
            split["last_only"],
            split["neither"],
            split["cheaper_first"],
            split["equal"],
            split["cheaper_last"],
        ]
    )
    tables["share-caps"].append(
        [
            panel,
            d["no_premium"]["first"],
            d["no_premium"]["last"],
            d["own_joint"],
            d["own_cap"]["first"],
            d["own_cap"]["last"],
            *(d[c][k] for c in ("steps", "multiple") for k in ("minimum", "maximum")),
        ]
    )
    for rule, v in d["rules"].items():
        tables["share-rule"].append([panel, rule.title(), n, v["joint"], v["impossible"], v["dearer"], v["within"]])


def relaxations(cases):
    """What can one gain by allowing different first or different last blocks?"""
    conflicts = [r for r in cases if r["free"] is not None and r["both"] is None]
    # Releasing the first block still requires the two *last* blocks to match, and conversely.
    early = sum(r["last"] is not None for r in conflicts)
    late = sum(r["first"] is not None for r in conflicts)
    either = sum(r["first"] is not None and r["last"] is not None for r in conflicts)
    no_help = sum(r["first"] is None and r["last"] is None for r in conflicts)
    require(len(conflicts) == early + late - either + no_help, "unaccounted conflicts")
    peak = max(
        (100 * (Fraction(r[k], r["free"]) - 1) for r in cases for k in ("first", "last") if r[k] is not None),
        default=None,
    )
    return len(conflicts), early, late, either, no_help, peak


def report(results, tables, rows):
    changes = []
    for panel, values in results.items():
        count, early, late, either, neither, premium = relaxations([r for r in rows if r["panel"] == panel])
        n = values["unrestricted"]
        require(
            (count, early, late) == tuple(n[k] - n["both"] for k in ("free", "last", "first")),
            "relaxing agreement gives different counts",
        )
        changes.append(
            [panel, count, early, late, either, neither, "–" if premium is None else f"{float(premium):.5f}"]
        )
    heading = ("Set", "Conflicts", "Free first", "Free last", "Either", "Neither", "Maximum extra (%)")

    def show(k):
        return md_table(FIELDS[k], tables[k], 2 if k == "share-rule" else 1)

    intervals = []
    for panel, d in results.items():
        for scale in ("steps", "multiple"):
            first_ahead = d[scale]["first_ahead"]
            labels = ", ".join("[" + v["start"] + ", " + (v["end"] or "infinity") + ")" for v in first_ahead)
            intervals.append([panel, scale, labels or "None"])
    return f"""# Work required for both openings to finish

This [sensitivity analysis](sharing-work-plan.md) uses the starting guide and the four evaluated windows on
each opening. All counts here refer to pairs. One finish alone never meets the target. The task concerns
new attempts. Each opening already has a saved solution.

## Which choice to keep separate

{md_table(heading, changes)}

Conflicts are pairs where two finishes are possible, yet no common eight-second window produces two.
Free first allows the first blocks to differ and keeps the last block common (Last). Free last does the
reverse (First). Either counts the overlap. Neither means each choice alone still loses one finish.
The result can also be obtained by subtracting Both from Last and First in the next table.
The final column uses all finite First and Last costs, including pairs without a conflict.
It gives the largest percentage increase above Free for either constraint.

## Least cost with hindsight

For a common block value, take each opening's cheapest success using that value. Add the two costs and
minimise over common values. An empty set of successful choices has infinite cost. This is equivalent to
checking all 16 combinations of two windows. Each selected attempt costs its recorded steps and direct
checks of T + 3F for a verified finish at F. All other trials and opaque verification costs are outside the
bound. F in the column headings denotes First and L denotes Last.

{show("share-work")}

F only and L only identify the pairs allowing two successes under just one of the constraints. Neither
includes cases infeasible even without sharing. The last three columns compare minimum costs when each
constraint permits two successes. Both requires agreement on the full window. Some pairs may admit First
and Last separately without admitting Both.

## Caps on two selected branches per pair

{show("share-caps")}

Free F and Free L require the minimum possible work for two finishes without sharing to suffice under First
or Last. Pairs infeasible under Free remain failures and have no cost ratio. Own wins counts pairs
finishing both branches under Own. Own F and Own L cap work at the actual Own charge for that pair,
including failures. An early failure can make that cap small. The last four columns give the range of Last
minus First across all common step caps, then all common multiples of each pair's Free minimum. The ranges
include zero before the first success. These are counts of pairs.

Intervals where First serves more pairs than Last include their left end and exclude their right end. A
fraction gives the exact multiplier.

{md_table(("Set", "Scale", "Intervals favouring First"), intervals, 3)}

## Choosing before the new searches

{show("share-rule")}

Fast and Probe share an ending after keeping each first block own. Won both counts pairs with two finishes
under that rule. The three final columns partition those pairs according to First. Impossible means no
common first block can do this on the tested menu. Dearer means any successful First choice would require
more work than this rule spent, including the two probes when applicable. Within includes exact cost ties.
Probe repeats playback charges on earlier data, reusing the starting trace, and pays all trace and replay
charges on the fastest starting laps.

The comparison gives hindsight free information about all outcomes. It cannot tell an editor which
alternative to select, how to save work compared with keeping both laps or what would happen on a new
stream. Costs include the measured traces and planning steps. The original five tracks built one reference
trace per attempt. The later sets built three.
"""


def generate(complete=True):
    require(sha(PLAN) == PLAN_SHA, "changed analysis plan")
    inputs = list(earlier())
    if complete:
        inputs.append(repeated())
    results, rows, curves, tables = {}, [], [], {k: [] for k in FIELDS}
    for panel, pairs in inputs:
        data, cv = comparisons(list(pairs.values()))
        results[panel] = data
        tabulate(panel, data, tables)
        for p, r in sorted(pairs.items()):
            rows.append(
                dict(
                    panel=panel,
                    track=p[0],
                    seed=p[1] if len(p) == 3 else None,
                    worker=p[2] if len(p) == 3 else None,
                    replicate=p[1] if len(p) == 2 else None,
                    **r,
                )
            )
        curves.extend(dict(panel=panel, **r) for r in cv)
    folder = OUT / "layouts"
    files = {
        folder / "sharing-work.json": json_text(dict(plan_sha256=PLAN_SHA, panels=results)),
        folder / "sharing-work-cases.csv": csv_text(rows),
        folder / "sharing-work-caps.csv": csv_text(curves),
        DOC / "layouts/sharing-work-report.md": report(results, tables, rows),
    }
    for k, fields in FIELDS.items():
        left = 2 if k == "share-rule" else 1
        body = [[("$" + str(x) + "$") if isinstance(x, int) and x < 0 else x for x in row] for row in tables[k]]
        files[TEX / (k + ".tex")] = tex_table("l" * left + "r" * (len(fields) - left), fields, body, small=True)
    return results, files


def verify(write=False, complete=True):
    results, files = generate(complete)
    emit(files, write)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--earlier", action="store_true")
    args = parser.parse_args()
    checks = verify(args.write, not args.earlier)
    print("Checked work for two finishes on", {name: v["pairs"] for name, v in checks.items()})
