"""Recount joint finishes and the cost of keeping each first block fixed.

The comparisons are retrospective. Evaluate both complete menus, then allow
each search to stop once it has decided whether both cars can finish.
"""

import argparse
import csv
from fractions import Fraction
from itertools import product

import acg_certificate as certificate
import acg_ending_report as endings
import acg_fast_report as fast
import acg_sharing as sharing
import acg_streams_results as streams
from acg_report_io import DOC, OUT, TEX, csv_text, emit, md_table, read, require, tex_table

WINDOWS = sharing.BLOCKS
NAMES = ("Five", "Nine", "Fresh R0", "Fresh R1", "Fresh R2", "Fresh R3")
ORDERS = tuple(product((0, 1), repeat=3))


def count(bits, costs, faster, probe):
    """Two openings, each with trials in absolute AA, AB, BA, BB order."""
    for cells in (bits, costs):
        require(len(cells) == 2 and all(len(row) == 4 for row in cells), "expected two rows of four trials")
    require(all(type(x) is int and x in (0, 1) for row in bits for x in row), "nonbinary finish")
    require(all(type(x) is int and x > 0 for row in costs for x in row), "missing charge")
    require(faster in ("A", "B") and probe in ("A", "B"), "missing donor")
    a, b = bits
    first, last = (
        max(a[i] + b[j] for i, j in product(range(4), repeat=2) if WINDOWS[i][k] == WINDOWS[j][k]) for k in (0, 1)
    )
    # Only AA and AB can keep A's start. Only BA and BB can keep B's.
    by_ending = {"A": a[0] + b[2], "B": a[1] + b[3]}
    keep = max(by_ending.values())
    own = a[0] + b[3]
    require(keep <= last, "restricting a menu increased its optimum")
    if first < last and own:
        require(keep == 2, "a successful own window forces the orientation of disjoint first suppliers")
    return dict(
        first=int(first == 2),
        last=int(last == 2),
        gained=int(last > first),
        lost=int(first > last),
        keep=int(keep == 2),
        coin_halves=sum(x == 2 for x in by_ending.values()),
        fast=int(by_ending[faster] == 2),
        probe=int(by_ending[probe] == 2),
        own=int(own == 2),
        last_finishes=last,
        keep_finishes=keep,
        full_steps=sum(map(sum, costs)),
        keep_steps=sum(costs[0][:2]) + sum(costs[1][2:]),
    )


def stopping(bits, costs, faster, order):
    """Compare Last and Keep under the same ending and opening order.

    Bit 0 selects the faster (0) or slower (1) ending to test first. Bits 1
    and 2 choose recipient (0) or donor (1) first for each respective ending.
    Both searches try the opening's own first block first. Only Last can retry.
    """
    require(order in ORDERS and faster in ("A", "B"), "invalid order or faster lap")
    first, fast_donor, slow_donor = order
    schedule = certificate.relabel((first, 1 - fast_donor, slow_donor, 0, 1, 0, 1), "AB".index(faster))
    last, price, seen = certificate.measure(bits, costs, 1, schedule)
    paid = []
    for ending in (schedule[0], 1 - schedule[0]):
        lead = schedule[1 + ending]
        for arm in (lead, 1 - lead):
            column = 2 * arm + ending
            paid.append(costs[arm][column])
            if not bits[arm][column]:
                break
        else:
            keep = True
            break
    else:
        keep = False
    return last, int(keep), dict(
        last_trials=len(seen), keep_trials=len(paid), last_stop_steps=price, keep_stop_steps=sum(paid)
    )


def case(panel, key, bits, costs, choice):
    scores = count(bits, costs, choice["fast"], choice["probe"])
    # Cross-check against the existing full joint-assignment enumerator.
    board = {who: dict(zip(WINDOWS, row, strict=True)) for who, row in zip("AB", bits, strict=True)}
    ref = streams.score(board, choice["fast"], choice["probe"])
    require(all(scores[k] == int(ref[k] == 2) for k in ("first", "last", "own", "fast", "probe")), "joint tally")
    require(scores["last_finishes"] == ref["last"] and scores["gained"] - scores["lost"] == ref["direction"], "margin")
    labels = dict(
        panel=panel,
        track=key[0],
        seed=key[1] if len(key) == 3 else None,
        worker=key[2] if len(key) == 3 else None,
        replicate=key[1] if len(key) == 2 else None,
    )
    matched = []
    for order in ORDERS:
        last, keep, work = stopping(bits, costs, choice["fast"], order)
        require((last, keep) == (scores["last"], scores["keep"]), "stopping changed the decision")
        require(work["keep_stop_steps"] <= scores["keep_steps"], "repeated Keep trial")
        require(work["last_stop_steps"] <= scores["full_steps"], "repeated Last trial")
        matched.append(dict(**labels, slower_first=order[0], fast_donor=order[1], slow_donor=order[2], **work))
    return dict(**labels, **scores), matched


def measured():
    old = endings.decisions()
    for source, panel in (("old", "Five"), ("new", "Nine")):
        pairs, _ = sharing.evaluate(source)
        require(old[source].keys() == pairs.keys(), "missing ending choice")
        for key, pair in sorted(pairs.items()):
            bits = [[int(t.finish is not None) for t in row] for row in pair.matrix]
            costs = [
                [t.ticks + (pair.base + 3 * t.finish if t.finish is not None else 0) for t in row]
                for row in pair.matrix
            ]
            yield case(panel, key, bits, costs, old[source][key])

    frozen = read(fast.FOLDER / "decisions.json")["choices"]
    choices = {tuple(e["pair"]): e for e in frozen}
    require(len(choices) == len(frozen) == 69, "incomplete fixed choices")
    for phase, rounds in (("play", (0,)), ("streams", (1, 2, 3))):
        records = fast.index(read(fast.FOLDER / phase / "results.json"))
        require(len(records) == 8 * len(rounds) * len(choices), "wrong trial count")
        for k in rounds:
            for key, choice in sorted(choices.items()):
                raw = streams.board(records, key, k)
                trials = [[raw[who][w] for w in WINDOWS] for who in "AB"]
                bits = [[int(t["row"]["finish_ms"] is not None) for t in row] for row in trials]
                costs = [[streams.charge(t) for t in row] for row in trials]
                yield case(f"Fresh R{k}", key, bits, costs, choice)


def collect():
    for row, _ in measured():
        yield row


def summarize(cases):
    summaries = []
    for name, n in zip(NAMES, (122, 54, 69, 69, 69, 69), strict=True):
        rows = [r for r in cases if r["panel"] == name]
        require(len(rows) == n, "incomplete panel")
        totals = {
            k: sum(r[k] for r in rows) for k in rows[0] if k not in ("panel", "track", "seed", "worker", "replicate")
        }
        require(totals["last"] - totals["first"] == totals["gained"] - totals["lost"], "joint difference")
        summaries.append(dict(panel=name, pairs=n, **totals))
    require(sum(row["pairs"] for row in summaries) == len(cases), "unknown panel")
    return summaries


def check_charges(cases, orders):
    """Reconcile each pair with the earlier ledger used for ordered search."""

    def key(row):
        return (
            row["panel"].removeprefix("Fresh "),
            row["track"],
            *(str(row[k]) if row[k] is not None else "" for k in ("seed", "worker", "replicate")),
        )

    indexed = {key(row): row for row in cases}
    main = {key(r): r for r in orders if not (r["slower_first"] or r["fast_donor"] or r["slow_donor"])}
    require(main.keys() == indexed.keys(), "missing matched decision")
    require(len(indexed) == len(cases), "duplicate pair")
    seen = set()
    with (OUT / "layouts/certificate-queries.csv").open(encoding="utf-8", newline="") as f:
        for entry in csv.DictReader(f):
            k, slot = key(entry), entry["slot"].lower()
            require(k in indexed and slot in ("first", "last") and (k, slot) not in seen, "unexpected query")
            row = indexed[k]
            require(int(entry["yes"]) == row[slot] and int(entry["complete"]) == row["full_steps"], "record mismatch")
            if slot == "last":
                require(main[k]["last_trials"] == int(entry["trials_main"]), "ordered trial count")
                require(main[k]["last_stop_steps"] == int(entry["cost_main"]), "ordered charge")
            seen.add((k, slot))
    require(len(seen) == 2 * len(cases), "missing ordered-search query")


def matched_summary(orders, name, n):
    """Percentages compare two sums at one fixed order over the entire set."""
    panel = [v for v in orders if v["panel"] == name]
    ratios = []
    for code in ORDERS:
        rows = [r for r in panel if (r["slower_first"], r["fast_donor"], r["slow_donor"]) == code]
        require(len(rows) == n, "incomplete stopping order")
        total = [sum(r[k] for r in rows) for k in ("last_trials", "keep_trials", "last_stop_steps", "keep_stop_steps")]
        ratios.append(Fraction(total[3], total[2]))
        if code == (0, 0, 0):
            example = [name, *[f"{x:,}" for x in total], f"{100 * float(ratios[-1]):.1f}"]
    limits = [f"{100 * float(value):.1f}" for value in (min(ratios), max(ratios))]
    return example + ["–".join(limits)]


def verify(write=False):
    cases, orders = [], []
    for row, matched in measured():
        cases.append(row)
        orders.extend(matched)
    check_charges(cases, orders)
    summary = summarize(cases)
    counts = ["Set", "Pairs", "First", "Last", "Gain", "Loss", "Keep", "Coin", "Fast", "Probe", "Own"]
    work = ["Set", "Last", "Keep", "All steps", "Keep steps", "Share"]
    stopping_fields = ["Set", "Last trials", "Keep trials", "Last steps", "Keep steps", "Share (%)", "Range (%)"]
    rows, costs, decisions = [], [], []
    for v in summary:
        coin = f"{float(Fraction(v['coin_halves'], 2)):g}"
        share = f"{100 * v['keep_steps'] / v['full_steps']:.1f}"
        rows.append(
            [
                v["panel"],
                v["pairs"],
                v["first"],
                v["last"],
                v["gained"],
                v["lost"],
                v["keep"],
                coin,
                v["fast"],
                v["probe"],
                v["own"],
            ]
        )
        costs.append(
            [
                v["panel"],
                v["last_finishes"],
                v["keep_finishes"],
                f"{v['full_steps']:,}",
                f"{v['keep_steps']:,}",
                share,
            ]
        )
        decisions.append(matched_summary(orders, v["panel"], v["pairs"]))
    report = [
        "# Keeping each first block and testing just two endings",
        "2 January 2027. Retrospective analysis of known results. The input is the same set of eight "
        "trials per pair used for First and Last. No additional driving runs entered this comparison. "
        "R1 to R3 change only the replanning draws on the same 69 pairs as Fresh R0. Keep the rounds separate.",
        "## Pairs in which both cars finish",
        "First and Last use all eight trials and choose the best assignment under their respective agreement "
        "rules. Gain and Loss refer to the switch from First to Last. Keep requires each car's first block to "
        "come from its own lap. It compares the two endings in hindsight. Coin, Fast and Probe choose between "
        "those endings before replanning. Coin gives the exact expectation under an equal chance of either "
        "ending. Own keeps both original windows and imposes no agreement.",
        md_table(counts, rows),
        "## Individual finishes and cost of exhaustive evaluation",
        "Each pair can supply up to two finishes. The full search pays for eight trials and Keep pays for "
        "four per pair. The latter are AA and AB for opening A and BA and BB for opening B. Compare "
        "(AA, BA) with (AB, BB) to find the better shared ending. A trial counts even if playback exits early. "
        "Charge its recorded simulator steps plus T + 3F direct checks on a finish at time F in milliseconds. "
        "Share gives Keep's percentage of All steps, without rounding either input.",
        md_table(work, costs),
        "The four retained trials can cost over half the work because failures in the omitted trials can come "
        "early. These are costs of evaluating complete menus on the recorded pairs. The numbers do not "
        "measure elapsed time.",
        "## Stopping once the joint decision is known",
        "Try the faster saved lap's ending first (A on a tie), testing the recipient before the donor. "
        "For Last, try each opening's own first block first and change it only on failure. Keep skips that "
        "retry. Both abandon an ending when one car has no successful option. Stop on two finishes with "
        "the same ending or after ruling out both endings. These decisions reproduce the pair counts above. "
        "They need not find a lone finish or the fastest times.",
        md_table(stopping_fields, decisions),
        "Share compares the two total charges for this example order. Range gives the smallest and largest "
        "share across eight matched orders, each fixed across the set. The three binary choices are which "
        "ending comes first and, for each ending, whether its donor or recipient goes first. In "
        "results/research/acg-followup/layouts/joint-orders.csv the slower_first, fast_donor and slow_donor "
        "columns use one for the slower ending first or the named donor first. Three zeros give the example.",
        "A smaller menu can cost more on a single pair. On Winter 2, Fresh R0 replicate 3, try the slower "
        "ending first and each donor first. B finishes with BB and A fails with AB. Last succeeds by trying "
        "BB on A. Keep instead tests AA on A and BA on B. This costs 34,189,952 steps against 25,631,569 "
        "for Last. The comparison assumes that skipping or reordering trials never changes their outcomes "
        "or individual charges.",
        "Run python3 -B tools/acg_joint_finishes.py from the repository root. The pair rows in "
        "results/research/acg-followup/layouts/joint-finishes.csv record the two possible coin outcomes "
        "as a count in coin_halves. Divide by two for the expected contribution of a pair.",
    ]
    emit(
        {
            OUT / "layouts/joint-finishes.csv": csv_text(cases),
            OUT / "layouts/joint-orders.csv": csv_text(orders),
            DOC / "layouts/joint-finishes.md": "\n\n".join(report) + "\n",
            TEX / "joint-finishes.tex": tex_table("lrrrrrrrrrr", counts, rows, small=True),
            TEX / "joint-work.tex": tex_table(
                "lrrrrrr",
                work + ["Stop"],
                [r + [s[-1]] for r, s in zip(costs, decisions, strict=True)],
                small=True,
            ),
        },
        write,
    )
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    for panel in verify(args.write):
        print(panel["panel"], panel["keep"], "of", panel["last"], "joint successes retained")
