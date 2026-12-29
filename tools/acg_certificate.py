"""Exact cost of discovering a double finish (or exhausting both suppliers).

This analysis is retrospective. Only the lookup function sees a cell's result.
An order specifies seven binary choices, including choices that are never visited.
"""

from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
from math import lcm

import acg_sharing as grid
import acg_sharing_work as work
from acg_report_io import require

BITS = (0, 1)
ORDERS = tuple(product(BITS, repeat=7))
SLOTS = ("First", "Last")
UNITS = ("cost", "trials")
PANELS = {"Five": 122, "Nine": 54, "R0": 69, "R1": 69, "R2": 69, "R3": 69}
MODES = ("main", "uniform", "lower", "upper")


def main_order(faster):
    # Prefer faster supplier. For each possible supplier try the recipient first.
    # The final four bits give the free supplier, indexed by (shared supplier, arm).
    require(faster in BITS, "missing faster solution")
    return faster, 1, 0, 0, 1, 0, 1


def search(lookup, shared, schedule):
    """Return a binary decision using only answers to queries already made."""
    for common in (schedule[0], 1 - schedule[0]):
        first_opening = schedule[1 + common]
        for arm in (first_opening, 1 - first_opening):
            first_free = schedule[3 + 2 * common + arm]
            for free in (first_free, 1 - first_free):
                column = 2 * common + free if shared == 0 else 2 * free + common
                if lookup(arm, column):
                    break
            else:
                # This opening cannot finish with this common supplier.
                break
        else:
            # A win on each opening under the same supplier.
            return 1
    return 0


def measure(wins, costs, shared, schedule):
    """Charge every visited cell. No information about future costs reaches search()."""
    seen = []

    def lookup(arm, col):
        seen.append((arm, col))
        return wins[arm][col]

    result = search(lookup, shared, schedule)
    price = sum(costs[a][v] for a, v in seen)
    return result, price, seen


def lower_bound(wins, costs, shared):
    """Cheapest proof among all cell sets when the eight bits are otherwise unrestricted."""
    proofs = []
    disproofs = []
    for donor in "AB":
        cols = [i for i, key in enumerate(grid.BLOCKS) if key[shared] == donor]
        best = []
        failed = []
        for arm in BITS:
            choices = [costs[arm][i] for i in cols if wins[arm][i]]
            if choices:
                best.append(min(choices))
            else:
                failed.append(sum(costs[arm][i] for i in cols))
        if failed:
            disproofs.append(min(failed))
        else:
            proofs.append(sum(best))
    return (1, min(proofs)) if proofs else (0, sum(disproofs))


def profile(wins, costs, faster, shared, *, prices=None):
    """One complete table and one constraint, with a distribution over all static orders."""
    require(shared in BITS and faster in BITS, "invalid index")
    for matrix in (wins, costs):
        require(len(matrix) == 2 and all(len(row) == 4 for row in matrix), "incorrect table dimensions")
    require(all(type(v) is int and v in BITS for row in wins for v in row), "missing binary outcome")
    require(all(type(v) is int and v > 0 for row in costs for v in row), "invalid cost")
    yes, minimum = lower_bound(wins, costs, shared)
    selected = main_order(faster)
    hist = {u: Counter() for u in UNITS}
    summary, trace = {"yes": yes}, ""
    for order in ORDERS:
        answer, cost, seen = measure(wins, costs, shared, order)
        require(answer == yes and len(set(seen)) == len(seen), "inconsistent or repeated query")
        hist["cost"][cost] += 1
        hist["trials"][len(seen)] += 1
        if prices is not None:
            prices[order] = (cost, len(seen))
        if order == selected:
            trace = " ".join(f"{'AB'[a]}/{grid.BLOCKS[w]}{'+' if wins[a][w] else '-'}" for a, w in seen)
            summary.update(cost_main=cost, trials_main=len(seen))
    for k, values in hist.items():
        require(values.total() == 128 and values[summary[k + "_main"]] > 0, "incomplete order coverage")
        summary[k + "_min"] = min(values)
        summary[k + "_max"] = max(values)
        summary[k + "_sum"] = sum(v * n for v, n in values.items())
    require(summary["cost_min"] == minimum, "cheapest evidence not attained")
    require(summary["trials_min"] == (2 if yes else 4), "incorrect minimum number of queries")
    return summary, trace, hist


def panel(name, pairs, prefixes):
    """Compare to an independent recursion, the joint maximum and minimum costs with hindsight."""
    from acg_certificate_audit import audit, dominance, histograms

    records, stats = [], {slot: {u: Counter() for u in UNITS} for slot in SLOTS}
    appearances, tables = [], []
    for key, pair in sorted(pairs.items()):
        wins = tuple(tuple(int(t.finish is not None) for t in row) for row in pair.matrix)
        costs = tuple(tuple(work.charge(pair.base, t) for t in row) for row in pair.matrix)
        faster = int(pair.saved[1] < pair.saved[0])
        complete = sum(map(sum, costs))
        best = work.charges(pair)
        tables.append((wins, costs, faster))
        for i, slot in enumerate(SLOTS):
            prices = {}
            summary, trace, hist = profile(wins, costs, faster, i, prices=prices)
            require(summary == audit(wins, costs, faster, i), "decision tree recursion disagrees with enumeration")
            require(hist == histograms(wins, costs, faster, i), "decision tree cost distributions disagree")
            if summary["yes"]:
                appearances.append((slot, faster, prices))
                for u, freq in hist.items():
                    stats[slot][u].update(freq)
                require(best[slot.lower()] == summary["cost_min"], "changed original minimum")
            else:
                require(best[slot.lower()] is None, "incorrect disproof")
            require(summary["cost_max"] <= complete, "reused a trial")
            records.append(
                dict(
                    panel=name,
                    track=key[0],
                    seed=key[1] if len(key) == 3 else None,
                    worker=key[2] if len(key) == 3 else None,
                    replicate=key[1] if len(key) == 2 else None,
                    standard_prefix=prefixes[key][0][2],
                    cut=prefixes[key][0][1],
                    faster="AB"[faster],
                    slot=slot,
                    trace=trace,
                    complete=complete,
                    **summary,
                )
            )
    require(len(records) == 2 * PANELS[name], "incomplete panel")
    front, orders = [], {}
    for unit in UNITS:
        rows = frontiers(name, records, stats, unit)
        orders[unit] = {}
        for by_speed in (False, True):
            label = "speed" if by_speed else "ab"
            checks = sweep(rows, appearances, by_speed, unit)
            if unit == "cost":
                require(checks["dominates"] == dominance(tables, by_speed), "independent sorted costs disagree")
            orders[unit][label] = checks
        orders[unit]["bounds"] = bounds(rows)
        orders[unit]["prefixes"] = sensitivity(rows, records, unit)
        front.extend(rows)
    groups = {
        "tracks": ("track",),
        "prefixes": ("track", "cut", "standard_prefix"),
    }
    orders["weighted"] = {k: weighted(records, appearances, fields) for k, fields in groups.items()}
    return records, front, orders


def frontiers(name, records, stats, unit):
    """All integer cap breakpoints. Only completed positive decisions count here."""
    jumps = {k: Counter() for k in SLOTS}
    for slot, group in jumps.items():
        for cap, count in stats[slot][unit].items():
            group[cap, "uniform"] += count
    for item in records:
        if item["yes"]:
            for mode in ("main", "min", "max"):
                jumps[item["slot"]][item[unit + "_" + mode], mode] += 1
    caps = {v for slot in SLOTS for v, _ in jumps[slot]}
    caps |= {0} if unit == "cost" else set(range(9))
    totals, rows = {s: Counter() for s in SLOTS}, []
    for cap in sorted(caps):
        for slot, group in jumps.items():
            for mode in ("main", "min", "max", "uniform"):
                totals[slot][mode] += group[cap, mode]
            t = totals[slot]
            require(t["max"] <= t["main"] <= t["min"], "main result outside envelopes")
            require(128 * t["max"] <= t["uniform"] <= 128 * t["min"], "expected result outside envelopes")
        first, last = (totals[s] for s in SLOTS)
        row = dict(panel=name, unit=unit, cap=cap)
        for k, obj in (("first", first), ("last", last)):
            row.update({k + "_" + mode: obj[mode] for mode in ("main", "uniform", "min", "max")})
        row.update(
            main=last["main"] - first["main"],
            uniform=last["uniform"] - first["uniform"],
            lower=last["max"] - first["min"],
            upper=last["min"] - first["max"],
        )
        rows.append(row)
    for slot, t in totals.items():
        n = sum(r["yes"] for r in records if r["slot"] == slot)
        require(t["min"] == t["max"] == t["main"] == n and 128 * n == t["uniform"], "uncapped joint count")
    return rows


def bounds(rows):
    """Retain every range of caps where First leads, with inclusive endpoints."""
    result = {}
    for key in MODES:
        values = [r[key] for r in rows]
        lo = min(values)
        changes = []
        start = None
        for r in rows:
            if start is None and r[key] < 0:
                start = r["cap"]
            if start is not None and r[key] >= 0:
                changes.append([start, r["cap"] - 1])
                start = None
        if start is not None:
            changes.append([start, None])
        result[key] = dict(low=lo, high=max(values), first_min=rows[values.index(lo)]["cap"], negative=changes)
    return result


def relabel(order, first):
    """Interpret all bits in a common numbering of suppliers and of openings."""
    return (
        order[0] ^ first,
        *(order[1 + (c ^ first)] ^ first for c in BITS),
        *(order[3 + 2 * (c ^ first) + (a ^ first)] ^ first for c in BITS for a in BITS),
    )


def mask_above(counts):
    """For each integer, indicate the policies exceeding it by at least one success."""
    at = Counter()
    for i, n in enumerate(counts):
        at[n] |= 1 << i
    remaining = (1 << len(counts)) - 1
    masks = []
    for v in range(max(counts) + 1):
        remaining ^= at[v]
        masks.append(remaining)
    return masks


def sweep(rows, appearances, by_speed, unit):
    """Reject an order pair at the first cap where its First count exceeds its Last count.

    The same order is applied on every pair. At one breakpoint, bit j of bad[i]
    marks a First policy j that has led Last policy i at least once so far.
    """
    idx = UNITS.index(unit)
    tag = "speed" if by_speed else "ab"
    updates = defaultdict(list)
    lookup = {k: [relabel(z, k) for z in ORDERS] for k in BITS}
    for slot, faster, prices in appearances:
        for i, key in enumerate(lookup[faster if by_speed else 0]):
            updates[prices[key][idx]].append((slot, i))
    levels = {slot: [0] * len(ORDERS) for slot in SLOTS}
    bad = [0] * len(ORDERS)
    min_delta, max_delta, witness = 0, 0, None
    for row in rows:
        cap = row["cap"]
        for slot, k in updates.pop(cap, ()):
            levels[slot][k] += 1
        for slot, values in levels.items():
            field = slot.lower()
            require(sum(values) == row[field + "_uniform"], "global policies changed the expected count")
            row[tag + "_" + field + "_lo"] = min(values)
            row[tag + "_" + field + "_hi"] = max(values)
            if by_speed:
                require(values[ORDERS.index(main_order(0))] == row[field + "_main"], "main order mismatch")
        first, last = (levels[k] for k in SLOTS)
        delta = min(last) - max(first)
        if delta < min_delta:
            witness = dict(
                cap=cap, first=first.index(max(first)), last=last.index(min(last)), f=max(first), l=min(last)
            )
            min_delta = delta
        max_delta = max(max_delta, max(last) - min(first))
        masks = mask_above(first)
        for i, n in enumerate(last):
            if n < len(masks):
                bad[i] |= masks[n]
    require(not updates, "missing cap in ordered curve")
    return dict(
        dominates=len(ORDERS) ** 2 - sum(n.bit_count() for n in bad),
        diagonal=len(ORDERS) - sum((n >> i) & 1 for i, n in enumerate(bad)),
        low=min_delta,
        high=max_delta,
        witness=witness,
    )


def sensitivity(rows, records, unit):
    """Take any one pair per Standard prefix, using the same pair for both constraints."""
    a, b = records[::2], records[1::2]
    n = len(a)
    groups = defaultdict(list)
    events = defaultdict(list)
    for i, (f, m) in enumerate(zip(a, b, strict=True)):
        require((f["slot"], m["slot"]) == SLOTS, "invalid comparison")
        for k in ("panel", "track", "seed", "worker", "replicate", "standard_prefix", "cut"):
            require(f[k] == m[k], "unpaired condition")
        groups[f["track"], f["cut"], f["standard_prefix"]].append(i)
        for rec, sign in ((f, -1), (m, 1)):
            if rec["yes"]:
                events[rec[unit + "_main"]].append((i, sign))
    diff = [0] * n
    minimum = Fraction(0)
    for row in rows:
        for i, change in events.pop(row["cap"], ()):
            diff[i] += change
        require(sum(diff) == row["main"], "paired outcomes mismatch")
        groups_here = [[diff[i] for i in ids] for ids in groups.values()]
        row["representative_low"] = sum(map(min, groups_here))
        row["representative_high"] = sum(map(max, groups_here))
        total = sum(Fraction(sum(g), len(g)) for g in groups_here)
        minimum = min(minimum, total)
        row["equal_prefix"] = str(total / len(groups))
        require(row["representative_low"] <= total <= row["representative_high"], "weighting outside limits")
    require(not events, "missing cap for sensitivity")
    return dict(
        n=len(groups),
        min_equal=str(minimum / len(groups)),
        min_selected=min(r["representative_low"] for r in rows),
        final=[rows[-1]["representative_low"], rows[-1]["representative_high"]],
    )


def weighted(records, appearances, fields):
    """All fixed speed orders with equal weight per track or Standard prefix.

    Every group, even one without any possible double finish, contributes to
    the denominator. Convert its pair weights to exact integers for the sweep.
    """
    keys = [tuple(r[f] for f in fields) for r in records]
    require(keys[::2] == keys[1::2], "unpaired groups")
    counts = Counter(keys[::2])
    common = lcm(*counts.values())
    denom = common * len(counts)
    updates = defaultdict(list)
    positives = [(key, r["slot"]) for key, r in zip(keys, records, strict=True) if r["yes"]]
    lookup = {k: [relabel(z, k) for z in ORDERS] for k in BITS}
    for (key, slot), (s, faster, prices) in zip(positives, appearances, strict=True):
        require(s == slot, "weighted policy mixup")
        for i, order in enumerate(lookup[faster]):
            updates[prices[order][0]].append((s, i, common // counts[key]))
    first, last = [0] * 128, [0] * 128
    excluded = [0] * 128
    least, witness = 0, None
    for cap, changes in sorted(updates.items()):
        for slot, index, mass in changes:
            scores = first if slot == "First" else last
            scores[index] += mass
        low, high = min(last), max(first)
        if low >= high:
            continue
        if low - high < least:
            least = low - high
            witness = dict(cap=cap, first=first.index(high), last=last.index(low))
        before = {n: sum(1 << j for j, v in enumerate(first) if v > n) for n in set(last)}
        for i, n in enumerate(last):
            excluded[i] |= before[n]
    require(all(min(v) == max(v) <= denom for v in (first, last)), "uncapped results depend on order")
    return dict(
        n=len(counts),
        dominates=128**2 - sum(mask.bit_count() for mask in excluded),
        worst=str(Fraction(least, denom)),
        witness=witness,
    )
