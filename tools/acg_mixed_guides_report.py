"""Measure the limits of agreeing on one block under each recorded guide."""

import argparse
import math
from collections import Counter
from itertools import product

import acg_sharing as s
from acg_incumbent_choices import FOLDER, ledger
from acg_report_io import DOC, TEX, csv_text, emit, json_text, label, md_table, require, sha, tex_table

PLAN = DOC / "layouts/mixed-guides-plan.md"
PLAN_SHA = "b3cd2a9284df5fd9374f301a13210662983db4ffc0ca55cf22368919d4c6ba4a"
GUIDES = (*s.GUIDES, "any")
MIXED = ("OB", "BO")
TABLES = {
    "mixed-guides": ("Pairs", "Guide", "N", "OO", "OB", "BO", "BB", "Free", "Both", "First", "Last", "Low", "High"),
    "mixed-track": ("Track", "N", "Source", "Std", "Once", "Any", "Source gap", "Std gap", "Once gap", "Any gap"),
    "mixed-work": ("Guide", "Order", "N", "Exit", "Fin", "Late", "Miss", "Calls", "Search", "Replay"),
    "mixed-changes": ("Guide", "Order", "N", "Kept", "Gained", "Lost", "Failed", "Changed"),
}


def metrics(rows):
    """Rows use absolute donor order AA, AB, BA, BB on both openings."""
    require(len(rows) == 2 and all(len(row) == 4 for row in rows), "incomplete matrix")
    require(all(v in (0, 1) for row in rows for v in row), "nonbinary result")
    a, b = rows
    ordinary = dict(zip(s.ORDERS, (x + y for x, y in zip(a, reversed(b), strict=True)), strict=True))
    choices = tuple(dict(zip(s.BLOCKS, row, strict=True)) for row in rows)
    scores = dict(n=2, **ordinary)
    for name, positions in s.POSITIONS.items():
        best, lost = s.ceiling(choices, positions)
        scores[name] = best
        if positions:
            scores[name + "_conflicts"] = lost
    lo, hi = sorted([a[0] + b[2], a[1] + b[3]])
    require(hi <= scores["last"] and scores["both"] <= min(scores["first"], scores["last"]), "invalid maximum")
    require(scores["none"] >= max(*ordinary.values(), scores["first"], scores["last"]), "free ceiling")
    return dict(**scores, own_first_min=lo, own_first_max=hi)


def grant_best(trials):
    """Maximise inside each opening and window before constraining agreement."""
    require(set(trials) == set(s.GUIDES), "missing a guide")
    return tuple(tuple(max(m[i][j] for m in trials.values()) for j in range(4)) for i in range(2))


def changes(old, new):
    require(old.keys() == new.keys(), "unpaired guide change")
    counts = Counter((old[k], new[k]) for k in old)
    require(all(a in (0, 1) and b in (0, 1) for a, b in counts), "invalid comparison")
    return dict(
        n=len(old),
        kept=counts[1, 1],
        gained=counts[0, 1],
        lost=counts[1, 0],
        failed=counts[0, 0],
        changed=counts[0, 1] + counts[1, 0],
    )


def work(entries):
    group = Counter()
    for entry in entries:
        r, v = entry["row"], entry["verification"]
        ok = r["finish_ms"] is not None
        require((v is not None) == ok and (r["verified"] is True) == ok, "verification status")
        late = v["strict_violations"] if ok else []
        direct = entry["acquisition_verification_replay_ticks"] + (v["verification_replay_ticks"] if ok else 0)
        calls = entry["acquisition_verifier_calls"] + (v["verifier_calls"] if ok else 0)
        require(direct == (r["base_ms"] + 3 * r["finish_ms"] if ok else 0) and calls == 2 * ok, "verification work")
        stop, limit = r["b"] + 8000, r["base_ms"] + 300
        reserve = 7 * limit + stop + 517000 * math.ceil((limit - stop) / 1000)
        require(r["ticks"] + direct <= reserve <= r["cap"], "simulation cap")
        group.update(
            dict(
                jobs=1,
                finishes=int(ok),
                late_finishes=int(bool(late)),
                violations=len(late),
                verifier_calls=calls,
                replay=direct,
                steps=r["ticks"],
                charged=r["ticks"] + direct,
                reserve=reserve,
                exits=int(r["handoff"]["early"]),
            )
        )
    return dict(group)


def assemble(audit):
    require(sha(PLAN) == PLAN_SHA, "changed analysis plan")
    recovered, blocks, added = (ledger(phase) for phase in ("recovery", "blocks", "mixed-guides"))
    pairs, source = s.evaluate("new")
    require((len(pairs), len(recovered), len(blocks), len(added)) == (54, 1296, 216, 432), "attempt counts")
    # Build each row using absolute donors. On B, column AA is borrowed twice.
    data, distinct, patterns, summary, cases = {}, set(), {}, {}, []
    for p in pairs:
        hashes = [recovered[*p, "standard", "own", 8000, g]["row"]["guide_sha256"] for g in s.GUIDES]
        if len(set(hashes)) == 3:
            distinct.add(p)
        else:
            require(hashes[0] == hashes[1] != hashes[2], "unexpected guide identity")
        for r, own in zip(s.RECEIVERS, "AB", strict=True):
            for code in s.BLOCKS:
                order = "".join("O" if c == own else "B" for c in code)
                for g in s.GUIDES:
                    if code[0] == code[1]:
                        mode = "own" if code[0] == own else "exchange"
                        entry = recovered[*p, r, mode, 8000, g]
                    elif g == "source":
                        entry = blocks[*p, r, order]
                    else:
                        entry = added[*p, r, order, g]
                    row = entry["row"]
                    require(row["guide"] == g and row["h"] == 8000 and row["receiver"] == r, "assignment label")
                    if g != "source":
                        original = data[p, r, order, "source"]["row"]
                        for field in ("handoff", "prefix_sha256", "stream", "b", "limit_ms", "lock_sha256"):
                            require(row[field] == original[field], "changed playback or budget")
                    data[p, r, order, g] = entry
                    patterns.setdefault((p, g, r), []).append(int(row["finish_ms"] is not None))
        outcomes = {g: tuple(tuple(patterns[p, g, r]) for r in s.RECEIVERS) for g in s.GUIDES}
        outcomes["any"] = grant_best(outcomes)
        summary[p] = {g: metrics(m) for g, m in outcomes.items()}
        require(summary[p] == audit["pairs"][p], "independent pair counts")
        for g in s.GUIDES:
            require(all(summary[p]["any"][k] >= summary[p][g][k] for k in s.POSITIONS), "guide union monotonicity")
        for g, m in outcomes.items():
            binary = {
                r + "_" + seq: v for r, row in zip("AB", m, strict=True) for seq, v in zip(s.BLOCKS, row, strict=True)
            }
            cases.append(
                dict(track=p[0], replicate=p[1], guide=g, distinct=int(p in distinct), **binary, **summary[p][g])
            )
        require(all(source["pairs"][p][k] == summary[p]["source"][k] for k in s.POSITIONS), "original sharing totals")
    require(len(distinct) == 22 and len(data) == 1296 and len(cases) == 216, "four-window coverage")
    totals = s.totals(summary.values())
    subset = s.totals(summary[p] for p in distinct)
    tracks = {t: s.totals(m for p, m in summary.items() if p[0] == t) for t in sorted({p[0] for p in pairs})}
    require((totals, subset, tracks) == (audit["totals"], audit["distinct"], audit["tracks"]), "aggregate mismatch")
    splits = {g: s.distributions(row[g] for row in summary.values()) for g in GUIDES}
    for g, counts in splits.items():
        require(counts["first_only"] - counts["last_only"] == totals[g]["last"] - totals[g]["first"], "loss gap")
    return dict(totals=totals, distinct=subset, tracks=tracks, conflicts=splits), data, cases


def mixed(data, audit):
    wins, jobs = {}, {}
    for g in s.GUIDES:
        wins[g], jobs[g] = {}, {}
        for order in MIXED:
            group = {(p, r): v for (p, r, o, h), v in data.items() if (o, h) == (order, g)}
            wins[g][order] = {k: int(e["row"]["finish_ms"] is not None) for k, e in group.items()}
            jobs[g][order] = work(group.values())
            require(jobs[g][order]["jobs"] == 108, "wrong work denominator")
    comparison = {g: {o: changes(wins["source"][o], wins[g][o]) for o in MIXED} for g in s.RECEIVERS}
    changed = {o: sum(len({wins[g][o][k] for g in s.GUIDES}) > 1 for k in wins["source"][o]) for o in MIXED}
    require(sum(changed.values()) == audit["checks"]["mixed_changed"], "changed under either guide")
    for g in s.RECEIVERS:
        both = s.totals(comparison[g].values())
        require({k: both[k] for k in ("gained", "lost")} == audit["changes"][g], "changes by guide")
    for name, guides in (("mixed-guides", s.RECEIVERS), ("blocks", ("source",))):
        overall = s.totals(jobs[g][o] for g, o in product(guides, MIXED))
        require(overall.pop("exits") == 13 * len(guides), "missing playback exits")
        require(overall == audit["work"][name], "independent work counts")
    return dict(jobs=jobs, changes=comparison, changed=changed)


def tables(summary):
    counts, tracks, transitions, usage = [], [], [], []
    for title, name in (("All", "totals"), ("Distinct", "distinct")):
        for g in GUIDES:
            d = summary[name][g]
            counts.append(
                [
                    title,
                    g.title(),
                    d["n"],
                    *(d[k] for k in s.ORDERS),
                    d["none"],
                    d["both"],
                    d["first"],
                    d["last"],
                    d["own_first_min"],
                    d["own_first_max"],
                ]
            )
    for title, group in [*((label(k), v) for k, v in summary["tracks"].items()), ("All", summary["totals"])]:
        paired = [f"{d['first']}/{d['last']}" for d in (group[g] for g in GUIDES)]
        gaps = [group[g]["last"] - group[g]["first"] for g in GUIDES]
        tracks.append([title, group["source"]["n"], *paired, *gaps])
    for g, o in product(s.GUIDES, MIXED):
        d = summary["jobs"][g][o]
        usage.append(
            [
                g.title(),
                o,
                d["jobs"],
                d["exits"],
                d["finishes"],
                d["late_finishes"],
                d["violations"],
                d["verifier_calls"],
                f"{d['steps']:,}",
                f"{d['replay']:,}",
            ]
        )
        if g == "source":
            continue
        c = summary["changes"][g][o]
        transitions.append([g.title(), o, c["n"], c["kept"], c["gained"], c["lost"], c["failed"], c["changed"]])
    return {"mixed-guides": counts, "mixed-track": tracks, "mixed-work": usage, "mixed-changes": transitions}


def sensitivity(summary, cases):
    """Post-hoc reweighting under the three fixed guides, with each set of guides tied to the same pair."""
    from acg_sharing_weights import openings, weighted

    prefixes = openings("new")
    scores = {(r["track"], r["replicate"], r["guide"]): r for r in cases}
    require(len(scores) == 4 * len(prefixes), "missing guided pairs")
    values = []
    for scope in ("totals", "distinct"):
        pairs = [p for p in prefixes if scope == "totals" or scores[*p, "source"]["distinct"]]
        changes = {p: tuple(scores[*p, g]["last"] - scores[*p, g]["first"] for g in s.GUIDES) for p in pairs}
        units = (pairs, [p[0] for p in pairs], [prefixes[p] for p in pairs])
        want = (54, 9, 19) if scope == "totals" else (22, 7, 16)
        require(tuple(len(set(v)) for v in units) == want, "unit counts")
        results = [weighted(changes, dict(zip(pairs, group, strict=True))) for group in units]
        for j, g in enumerate(s.GUIDES):
            total = summary[scope][g]
            require(results[0][j] * total["n"] == 100 * (total["last"] - total["first"]), "pair-weighted percentage")
        values.extend(results)
    header = ("Guide", "54 pairs", "9 tracks", "19 cuts", "22 pairs", "7 tracks", "16 cuts")
    body = [[tag, *(f"{float(row[i]):+.2f}" for row in values)] for i, tag in enumerate(("Start", "Standard", "Once"))]
    return header, body


def worked_example(summary, data, cases):
    """The only guide and pair with a strict advantage for First. Descriptive selection."""
    reversals = [r for r in cases if r["guide"] != "any" and r["first"] > r["last"]]
    require(len(reversals) == 1, "recheck the unique reversal")
    key = reversals[0]
    p = (key["track"], key["replicate"])
    require(p == ("desert-5", 1) and key["guide"] == "once" and key["distinct"], "unexpected case")
    headings = ("Guide", "From A", "From B", "Can share", "All", "Distinct")
    branches, runs = [], []
    for g in s.GUIDES:
        title = "Start" if g == "source" else g.title()
        winners = []
        case = next(r for r in cases if (r["track"], r["replicate"], r["guide"]) == (*p, g))
        for r, own in zip(s.RECEIVERS, "AB", strict=True):
            times = []
            won = []
            for code in s.BLOCKS:
                index = code if own == "A" else code.translate(str.maketrans("AB", "BA"))
                order = index.replace("A", "O")
                row = data[p, r, order, g]["row"]
                t = row["finish_ms"]
                require(case[own + "_" + code] == int(t is not None), "incorrect example")
                require(row["b"] == 1000 and row["base_ms"] == 28962, "wrong example timing")
                times.append(f"{t:,}" if t is not None else "---")
                if t is not None:
                    won.append(code)
            winners.append(won)
            runs.append([title, own, *times])
        common = sorted(set(winners[0]) & set(winners[1]))
        early, late = (case[part] == 2 for part in ("first", "last"))
        if common:
            require(early and late, "common window must share both blocks")
            compatible = "Window " + ", ".join(common)
        else:
            require(early != late, "case should allow just one block")
            compatible = "First only" if early else "Last only"
        counts = [f"{v['first']}/{v['last']}" for v in (summary[k][g] for k in ("totals", "distinct"))]
        branches.append([title, *(", ".join(cols) for cols in winners), compatible, *counts])
    return headings, branches, runs


def report(summary, rows):
    show = {k: md_table(TABLES[k], v, 2 if k != "mixed-track" else 1) for k, v in rows.items()}
    changed = sum(summary["changed"].values())
    jobs = s.totals(summary["jobs"][g][o] for g, o in product(s.RECEIVERS, MIXED))
    gaps = [d["last"] - d["first"] for d in (summary["totals"][g] for g in GUIDES)]
    return f"""# Do the two openings still accept a common block when guidance changes?

The [plan](mixed-guides-plan.md) followed inspection of the starting-guide
mixed outcomes. We keep all 54 qualifying pairs and 108 receiving assignments.
We combine 648 existing intact outcomes at eight seconds and 216 mixed ones
under the starting guide with 432 mixed outcomes under the solution guides.
The 1,296 assignments reuse these same openings throughout.
Three-second attempts are outside this calculation.

## Holding one guide fixed

Source uses the starting lap. Standard and Once use each saved solution as
the guide after the scheduled handoff. This affects the planner's proposed
edits, alignment and scores. Time limits and checkpoint cutoffs still refer
to the starting lap. O means own, B borrowed, in four-second blocks. Each
OO, OB, BO or BB column gives finishes for that order on N receivers.
Free, Both, First and Last are maxima for unrestricted choice, a common
window or a common first or last block. Low and High keep the first block
own and give the worst and best totals when choosing the last block per
pair. All comparisons use outcomes already measured, including playback
failures. Distinct restricts the comparison to the 22 pairs in which all
three guide recordings differ.

{show["mixed-guides"]}

The differences Last minus First for Source, Standard and Once are
{gaps[0]}, {gaps[1]} and {gaps[2]} finishes. Picking the best guide separately
for every opening and assignment with hindsight gives {gaps[3]}. That last
row, Any, grants knowledge unavailable at decision time. It places no bound
on new input sequences or different random streams.

## Across layouts

Each cell gives First/Last. Gaps are Last minus First in finishes.

{show["mixed-track"]}

## Gains and losses for mixed windows

Compared with Source, Kept counts finishes under both guides, Gained only
under the replacement, Lost only under Source and Failed under neither.
Changed counts the two discordant groups. Across guides {changed} of 216
mixed assignments changed outcome at least once. Each is counted once
even when both replacement guides change the starting outcome.

{show["mixed-changes"]}

## Work and checks

The 432 new jobs took {jobs["steps"]:,} measured simulation steps plus
{jobs["replay"]:,} explicit verification steps. This excludes setup and
opaque verifier work. Exit counts playback deadline failures. Fin counts
verified finishes. Late counts finishes with any checkpoint later than the
starting lap's corresponding tick plus 2,000, Miss counts all such
crossings and Calls counts verifier calls in acquisition and fresh replay.
Source gives the earlier mixed runs for comparison.

{show["mixed-work"]}

All 128 mixed and 128 intact comparisons with identical Standard and
starting guides agreed on decision histories, measured steps and outcomes.
The comparison deliberately reuses the same streams and prior observations.
The separate checker agrees on all pair, track and overall counts.
"""


def verify(write=False):
    import acg_mixed_guides_audit as independent

    audit = independent.verify()
    summary, data, cases = assemble(audit)
    summary.update(mixed(data, audit), plan_sha256=PLAN_SHA, checks=audit["checks"], ledgers=audit["sha256"])
    rows = tables(summary)
    zhead, zbody = sensitivity(summary, cases)
    head, branches, runs = worked_example(summary, data, cases)
    example = md_table(head, branches, 4)
    text = (
        report(summary, rows)
        + f"""
## One reversal on Desert 5

We selected replicate 1 after seeing the results. It was the only pair and fixed guide on which First
exceeded Last. For this pair the two openings were one second long. Each trial scheduled search after
another eight seconds. The middle columns list successful windows using absolute donors. The last two
columns give First/Last in total finishes across the 108 receivers and the 44 with distinct guides.

{example}

The same eight assignments give a shared complete window under starting guidance, only a common ending
under Standard and only a common first block under Once. A dash means the trial never finished within
its assigned conditions. Times are milliseconds.

{md_table(("Guide", "Opening", *s.BLOCKS), runs, 2)}

## Sensitivity to repeated prefixes

This further calculation followed inspection of the results. We weight pairs, tracks and distinct
track-specific Standard openings (cuts) equally in turn. Figures are Last minus First in percentage
points, first on the entire sample and then on pairs with three distinct guiding laps.

{md_table(zhead, zbody)}
"""
    )
    files = {
        TEX / "guide-weighted.tex": tex_table("lrrrrrr", zhead, zbody, True),
        TEX / "guide-example.tex": tex_table("llllrr", head, branches, True),
        TEX / "guide-reversal.tex": tex_table("llrrrr", ("Guide", "Opening", *s.BLOCKS), runs, True),
        FOLDER / "mixed-guides-summary.json": json_text(summary),
        FOLDER / "mixed-guides-cases.csv": csv_text(cases),
        DOC / "layouts/mixed-guides-report.md": text,
    }
    for k, body in rows.items():
        head = TABLES[k]
        left = 1 if k == "mixed-track" else 2
        files[TEX / (k + ".tex")] = tex_table("l" * left + "r" * (len(head) - left), head, body, True)
    emit(files, write)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    for guide, row in verify(parser.parse_args().write)["totals"].items():
        print(guide, row)
