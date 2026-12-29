"""Which recorded controls can serve both openings of a pair?

Each input to the calculation is a completed treatment, with exits retained.
This is a finite, retrospective comparison. No new simulator runs are needed.
"""

import csv
from dataclasses import dataclass, replace
from itertools import product

from acg_incumbent_choices import ledger
from acg_report_io import DOC, HISTORY, OUT, require, sha

PLAN = DOC / "layouts/sharing-plan.md"
PLAN_SHA = "93a016b2fed749be827f6315f4c5a36f0dc04dcbf5bcf17e6c78399505fbfcc4"
SENSITIVITY_SHA = "768f92ed9812c1a65ec13ab5454f14f07d9cd01439e5078fc6e89d03192e91ee"
RECEIVERS = ("standard", "once")
GUIDES = ("source", *RECEIVERS)
ORDERS = ("OO", "OB", "BO", "BB")
BLOCKS = ("AA", "AB", "BA", "BB")
POSITIONS = {"none": (), "first": (0,), "last": (1,), "both": (0, 1)}


@dataclass(frozen=True)
class Trial:
    finish: int | None
    ticks: int


@dataclass
class Pair:
    base: int
    saved: tuple[int, int]
    changes: tuple[int, int]
    # Absolute block order AA, AB, BA, BB on each row.
    matrix: tuple
    # Each intact row gives the outcome with A, then B, as donor.
    intact: dict


def ceiling(matrix, positions):
    """Project successful columns onto the coordinates required to agree."""
    left, right = [{tuple(k[p] for p in positions) for k, ok in row.items() if ok} for row in matrix]
    free = int(bool(left)) + int(bool(right))
    lost = int(bool(left and right and left.isdisjoint(right)))
    return free - lost, lost


def intact(rows):
    """Two possible controls, in the same order for both receivers."""
    (aa, ab), (ba, bb) = rows
    scores = [dict(zip("AB", row, strict=True)) for row in rows]
    free = ceiling(scores, ())[0]
    shared, conflict = ceiling(scores, (0,))
    own, exchange = aa + bb, ab + ba
    require(conflict == int(abs(own - exchange) == 2), "intact contrast identity")
    require(shared == max(aa + ba, ab + bb), "intact choice enumeration")
    return dict(none=free, both=shared, conflicts=conflict, own=own, exchange=exchange)


def policy(pair, choices):
    """Keep the other block own. The assignment uses only saved lap times."""
    ans = dict(finishes=0, steps=0, replay=0, better=0, tied=0, slower=0, failed=0, gain_ms=0)
    for row, code, saved in zip(pair.matrix, choices, pair.saved, strict=True):
        trial = row[BLOCKS.index(code)]
        ans["steps"] += trial.ticks
        if trial.finish is None:
            ans["failed"] += 1
            continue
        f = trial.finish
        ans["replay"] += pair.base + 3 * f
        ans["finishes"] += 1
        ans["gain_ms"] += max(0, saved - f)
        ans["better" if f < saved else "tied" if f == saved else "slower"] += 1
    return ans


def analyse(pair, guide="source"):
    outcomes = []
    for row in pair.matrix:
        require(len(row) == 4 and all(t.ticks > 0 for t in row), "incomplete trial matrix")
        wins = dict(zip(BLOCKS, (t.finish is not None for t in row), strict=True))
        # A/B are labels. When the underlying inputs coincide, either label
        # for that block has to give exactly the same outcome.
        for i, changed in enumerate(pair.changes):
            require(0 <= changed <= 4000, "changed ticks")
            if changed == 0:
                for a, b in product(BLOCKS, repeat=2):
                    if a[1 - i] == b[1 - i]:
                        require(wins[a] == wins[b], "inconsistent duplicate inputs")
        outcomes.append(wins)
    m = {}
    for key, positions in POSITIONS.items():
        highest, conflicts = ceiling(outcomes, positions)
        # Independently enumerate all assignments, including non-winners.
        attainable = [
            outcomes[0][a] + outcomes[1][b]
            for a, b in product(BLOCKS, repeat=2)
            if all(a[p] == b[p] for p in positions)
        ]
        require(highest == max(attainable), "projected and enumerated ceilings differ")
        m[key] = highest
        if positions:
            m[key + "_conflicts"] = conflicts
    m["own"] = outcomes[0]["AA"] + outcomes[1]["BB"]
    a = "A" if pair.saved[0] <= pair.saved[1] else "B"
    m["fast_first"] = policy(pair, (a + "A", a + "B"))
    m["fast_last"] = policy(pair, ("A" + a, "B" + a))
    counts = [policy(pair, ("A" + donor, "B" + donor))["finishes"] for donor in "AB"]
    m["own_first_min"], m["own_first_max"] = min(counts), max(counts)
    require(min(counts) <= m["fast_last"]["finishes"] <= max(counts) <= m["last"], "invalid last block range")
    for part in ("first", "last"):
        require(m["fast_" + part]["finishes"] <= m[part], "policy exceeded its ceiling")
    m["intact"] = {k: intact(rows) for k, rows in pair.intact.items()}
    require(guide in GUIDES and (8000, guide) in pair.intact, "unavailable guide")
    for i, row in enumerate(pair.intact[8000, guide]):
        require(tuple(row) == (outcomes[i]["AA"], outcomes[i]["BB"]), "different original controls under " + guide)
    return m


def totals(items):
    """All recorded quantities add across pairs. Disallow silent missing data."""
    items = list(items)
    if type(items[0]) is int:
        require(all(type(v) is int for v in items), "non-integer count")
        return sum(items)
    require(all(row.keys() == items[0].keys() for row in items), "inconsistent set of keys")
    return {k: totals(r[k] for r in items) for k in items[0]}


def csv_index(path, prefix, suffix=()):
    index = {}
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            key = (row["track"], *(int(row[k]) for k in prefix), row["receiver"], *(row[k] for k in suffix))
            require(key not in index, "duplicate CSV entry")
            index[key] = row
    return index


def original():
    mix = csv_index(OUT / "placement/receivers.csv", ("seed", "worker"))
    runs = csv_index(HISTORY / "release_runs.csv", ("seed", "worker"), ("seconds", "donor"))
    keys = sorted({k[:3] for k in mix})
    require(len(keys) == 122 and len(mix) == 244 and len(runs) == 1708, "original coverage")
    pairs = {}
    for key in keys:
        data = [mix[*key, r] for r in RECEIVERS]
        base, times = int(data[0]["T"]), tuple(int(row["prior_ms"]) for row in data)
        matrices = []
        for i, x in enumerate(data):
            require(x["T"] == data[0]["T"] and x["cut"] == data[0]["cut"], "mismatched timing")
            require(all(x[k] == data[0][k] for k in ("early_changes", "late_changes")), "block distances")
            entries = [Trial(int(x[s + "_finish_ms"] or 0) or None, int(x[s + "_steps"])) for s in ORDERS]
            require("".join(str(int(t.finish is not None)) for t in entries) == x["outcomes"], "order recoding")
            matrices.append(tuple(reversed(entries)) if i else tuple(entries))
        uncut = {
            (h * 1000, "source"): tuple(
                tuple(bool(runs[*key, r, str(h), donor]["finish_ms"]) for donor in RECEIVERS) for r in RECEIVERS
            )
            for h in (1, 3, 8)
        }
        changes = tuple(int(data[0][k]) for k in ("early_changes", "late_changes"))
        pairs[key] = Pair(base, times, changes, tuple(matrices), uncut)
    return pairs


def further():
    gen, eligible = ledger("generation"), ledger("qualification")
    crossed, mixed = ledger("recovery"), ledger("blocks")
    keys = [k for k, v in eligible.items() if v["qualification"]["eligible"]]
    require(len(keys) == 54 and len(crossed) == 1296 and len(mixed) == 216, "additional coverage")
    pairs = {}
    for key in sorted(keys):
        q = eligible[key]["qualification"]
        times = tuple(gen[*key, r]["row"]["finish_ms"] for r in RECEIVERS)
        matrices = []
        changes = tuple(mixed[*key, "standard", "OB"]["row"]["between_tape_changes"])
        for i, r in enumerate(RECEIVERS):
            rows = (
                crossed[*key, r, "own", 8000, "source"]["row"],
                mixed[*key, r, "OB"]["row"],
                mixed[*key, r, "BO"]["row"],
                crossed[*key, r, "exchange", 8000, "source"]["row"],
            )
            require(all(x["b"] == q["b"] and x["base_ms"] == q["base_ms"] for x in rows), "different timing")
            require(all(tuple(x["between_tape_changes"]) == changes for x in rows[1:3]), "different blocks")
            entries = tuple(Trial(x["finish_ms"], x["ticks"]) for x in rows)
            matrices.append(tuple(reversed(entries)) if i else entries)
        uncut = {}
        for h in (3000, 8000):
            for g in GUIDES:
                uncut[h, g] = tuple(
                    tuple(
                        crossed[*key, r, "own" if r == d else "exchange", h, g]["row"]["finish_ms"] is not None
                        for d in RECEIVERS
                    )
                    for r in RECEIVERS
                )
            uncut[h, "any"] = tuple(tuple(any(uncut[h, g][i][j] for g in GUIDES) for j in range(2)) for i in range(2))
        pairs[key] = Pair(q["base_ms"], times, changes, tuple(matrices), uncut)
    return pairs


def evaluate(name):
    require(sha(PLAN) == PLAN_SHA, "changed sharing plan")
    require(sha(PLAN.with_name("sharing-sensitivity.md")) == SENSITIVITY_SHA, "changed sensitivity plan")
    require(name in ("old", "new"), "unknown panel")
    inputs = original() if name == "old" else further()
    pairs = {k: analyse(p) for k, p in inputs.items()}
    tracks = {t: totals(r for k, r in pairs.items() if k[0] == t) for t in sorted({k[0] for k in inputs})}
    return inputs, dict(pairs=pairs, tracks=tracks, totals=totals(pairs.values()))


def distributions(results):
    """Disjoint contributions to the loss under full agreement."""
    counts = dict(first_only=0, last_only=0, overlap=0, whole_only=0, no_loss=0)
    for m in results:
        first, last = m["first_conflicts"], m["last_conflicts"]
        if m["both_conflicts"]:
            key = {(1, 0): "first_only", (0, 1): "last_only", (1, 1): "overlap", (0, 0): "whole_only"}[first, last]
        else:
            require(not first and not last, "agreeing on an entire window implies agreeing on both parts")
            key = "no_loss"
        counts[key] += 1
    return counts


def alternatives():
    """Recover each additional fixed guide from the source ledgers and check the result independently."""
    import acg_mixed_guides_audit as audit

    intact, mixed = (ledger(k) for k in ("recovery", "mixed-guides"))
    checked = audit.verify()["pairs"]
    pairs = further()
    for g in RECEIVERS:
        trials, outcomes = {}, {}
        for p, base in pairs.items():
            rows = []
            for r in RECEIVERS:
                orders = [
                    intact[*p, r, "own", 8000, g],
                    mixed[*p, r, "OB", g],
                    mixed[*p, r, "BO", g],
                    intact[*p, r, "exchange", 8000, g],
                ]
                if r == "once":
                    orders.reverse()
                rows.append(tuple(Trial(v["row"]["finish_ms"], v["row"]["ticks"]) for v in orders))
            pair = trials[p] = replace(base, matrix=tuple(rows))
            m = outcomes[p] = analyse(pair, guide=g)
            require(all(m[k] == checked[p][g][k] for k in POSITIONS), "guide ceiling mismatch")
        tracks = {
            t: totals(v for p, v in outcomes.items() if p[0] == t) for t in sorted({k[0] for k in outcomes})
        }
        yield trials, dict(pairs=outcomes, tracks=tracks, totals=totals(outcomes.values()))
