"""Check finish-time replacement by sweeping exact delays on the reduced ledgers."""

import argparse
import csv
from collections import Counter
from itertools import product

if __package__:
    from . import acg_sharing_work_audit as work
else:
    import acg_sharing_work_audit as work

PLAN = "460b81bbba5520204f1ce63bf944620a32e6ef69b7f3378ced95a63512d8d21d"
MIXED = "a06cbfb12cbe4a0ec6179ce538f4e9bbb5610747884abda67a79c084df285af8"
FIELDS = (
    "panel guide track seed worker replicate to_last to_first free first last free_fastest first_fastest last_fastest"
).split()
check = work.check


def delay(targets, options, levels):
    """First delay at which the union of attainable targets covers the whole menu."""
    for level in levels:
        covered = set()
        for x, y in options:
            for a, b in targets:
                if (a is None or (x is not None and x <= a + level)) and (
                    b is None or (y is not None and y <= b + level)
                ):
                    covered.add((a, b))
        if len(covered) == len(set(targets)):
            return level
    return None


def score(left, right):
    """Inputs follow AA, AB, BA, BB on each opening. None denotes a failed attempt."""
    check(len(left) == len(right) == 4, "incomplete menu")
    menu = {"free": [], "first": [], "last": []}
    for i, j in product(range(4), repeat=2):
        outcome = (left[i], right[j])
        menu["free"].append(outcome)
        if i // 2 == j // 2:
            menu["first"].append(outcome)
        if i % 2 == j % 2:
            menu["last"].append(outcome)
    # Coverage can change only at zero or at a within-opening time difference.
    levels = {0}
    fastest = []
    for row in (left, right):
        times = {t for t in row if t is not None}
        check(all(type(t) is int and t > 0 for t in times), "bad finish time")
        levels.update(x - y for x, y in product(times, repeat=2) if x > y)
        fastest.append(min(times, default=None))
    counts, same, binary = {}, {}, {}
    for key, choices in menu.items():
        binary[key] = [(int(x is not None) or None, int(y is not None) or None) for x, y in choices]
        counts[key] = max((x or 0) + (y or 0) for x, y in binary[key])
        same[key + "_fastest"] = int(None not in fastest and tuple(fastest) in choices)
    result = {}
    for source, dest in (("first", "last"), ("last", "first")):
        d = delay(menu[source], menu[dest], sorted(levels))
        matched = delay(binary[source], binary[dest], [0]) == 0
        check(matched == (counts[source] <= counts[dest]) == (d is not None), "binary replacement")
        result["to_" + dest] = d
    return result | counts | same


def variants(original):
    check(work.digest(work.LAYOUTS / "mixed-guides/results.json") == MIXED, "mixed ledger digest")
    mixed, params = work.ledger("layouts/mixed-guides", 432)
    check(params["blocks_sha256"] == work.HISTORY["layouts/blocks"], "different original blocks")
    intact, _ = work.ledger("layouts/recovery", 1296)
    generated, _ = work.ledger("layouts/generation", 144)
    fixed = (
        "prefix_sha256",
        "lock_sha256",
        "stream",
        "draws",
        "handoff",
        "choice",
        "b",
        "limit_ms",
        "base_ms",
        "receiver",
        "mode",
        "order",
        "block_sha256",
        "checkpoint_limits",
    )
    for guide in work.ARMS:
        rows = {}
        for key, anchor in original.items():
            track, replicate, receiver, order = key
            if order in ("OO", "BB"):
                mode = "own" if order == "OO" else "exchange"
                entry = intact[track, replicate, receiver, mode, 8000, guide]
            else:
                entry = mixed[*key, guide]
            prior, r = anchor["row"], entry["row"]
            check(all(r.get(k) == prior.get(k) for k in fixed), "guide changed a fixed input")
            ref = generated[track, replicate, guide]["row"]
            check(r["guide"] == guide and r["guide_ms"] == ref["finish_ms"], "guide identity")
            check(r["guide_sha256"] == ref["input_sha256"], "guide inputs")
            rows[key] = entry
        yield guide, rows


def reconstruct(complete=True):
    check(work.digest(work.DOCS / "layouts/sharing-times-plan.md") == PLAN, "time plan changed")
    panels = ("Five", "Nine", "Fastest") if complete else ("Five", "Nine")
    for panel in panels:
        selected, _, base, _ = work.fastest() if panel == "Fastest" else work.earlier(panel)
        check(set(base) == {(*p, r, o) for p, r, o in product(selected, work.ARMS, work.ORDERS)}, "coverage")
        for p, meta in selected.items():
            work.grid(panel, p, meta, base)
        extra = variants(base) if panel == "Nine" else ()
        for guide, rows in [("source", base), *extra]:
            for p in selected:
                matrix = []
                for arm, orders in zip(work.ARMS, (work.ORDERS, work.ORDERS[::-1]), strict=True):
                    times = []
                    for order in orders:
                        r = rows[*p, arm, order]["row"]
                        f = r["finish_ms"]
                        check(work.pair_id(r) == p and r["h"] == 8000, "pair or duration")
                        check((r["terminal"] == "finish") == (r["verified"] is True) == (f is not None), "finish flag")
                        check(f is None or f == r["end_frame"] <= r["base_ms"] + 300, "finish timing")
                        times.append(f)
                    matrix.append(times)
                identity = (p[1], p[2], None) if panel == "Five" else (None, None, p[1])
                yield dict(
                    panel=panel,
                    guide=guide,
                    track=p[0],
                    seed=identity[0],
                    worker=identity[1],
                    replicate=identity[2],
                    **score(*matrix),
                )


def summarize(rows):
    out = {}
    for label in dict.fromkeys((r["panel"], r["guide"]) for r in rows):
        group = [r for r in rows if (r["panel"], r["guide"]) == label]
        counts = {k: sum(r[k] for r in group) for k in FIELDS[8:]}
        counts["pairs"] = len(group)
        relation = Counter((r["to_last"] == 0, r["to_first"] == 0) for r in group)
        counts["last_both_first_neither"] = [
            relation[k] for k in ((True, False), (True, True), (False, True), (False, False))
        ]
        for key in ("to_last", "to_first"):
            finite = [r[key] for r in group if r[key] is not None]
            counts[key] = dict(
                zero=finite.count(0),
                positive=sum(t > 0 for t in finite),
                infinite=len(group) - len(finite),
                maximum=max(finite, default=None),
            )
        out[label] = counts
    return out


def verify(complete=True):
    rows = list(reconstruct(complete))
    expected = {tuple("" if r[k] is None else str(r[k]) for k in FIELDS) for r in rows}
    with (work.LAYOUTS / "sharing-times-cases.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        check(next(reader) == FIELDS, "times CSV header")
        for i, row in enumerate(reader, 2):
            check(tuple(row) in expected, f"unexpected or duplicate times row {i}")
            expected.remove(tuple(row))
    check(not expected, "missing times rows")
    return summarize(rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--earlier", action="store_true")
    for name, values in verify(not cli.parse_args().earlier).items():
        print(*name, values)
