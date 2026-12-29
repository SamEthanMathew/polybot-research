"""Independent finite-menu cost audit on reduced records. No game or analysis imports.

Run with --earlier for just the two historical Starting-guide panels. The
default also requires the closed Fastest play ledger and its frozen decisions.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "results/research"
FOLLOW = DATA / "acg-followup"
LAYOUTS = FOLLOW / "layouts"
DOCS = ROOT / "docs/research/acg-followup"
PLAN = "b057f0aee9ba70312f786aa09844fc54463651586492aabc808c8d0ecd1e7ab2"
FAST_PLAN = "1f98e4bec46a47f1ffa6dddc573362ae266d696c389d99d8bc72de0e1d7c3df0"
HISTORY = {
    "acg-extension/development": "13e862f7c9b5b8a5f2f1b0fbd8b00f40f5c18748fcb90c22f6f8ee356f9361ce",
    "acg-exchange/release": "55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e",
    "placement/controls": "465afded32b7f7acf65ee360feff672283fcf0ec92c4cd52f289eed1bd225883",
    "placement/switches": "767cb88a0bf00721152ad61a6f36d04679390e700ebfc9e8f1bdd5fa643202ba",
    "layouts/generation": "03b3bd1039aa8607d1770c0d90fbf3c7099c2c5f7872dd0e3a2b300fcb9fd548",
    "layouts/qualification": "51fd1e8b46a8db4073129d7ea505a19841ef1afb6cef4cf58cc29745a771d475",
    "layouts/blocks": "4b7e038b280a99e2b3bcb5705d9ad0bd7a2f657515fd7459aa0c88648162e84b",
    "layouts/recovery": "03d95a3cb0bdbbae178616dc76bbbdd57146d973f4a026c29c28195b6ad6d3cd",
    "ending-choices": "2e7ac241e8bd6de23562242b74ffd9807df545489821fa376aead49e977e97a3",
}
ARMS = ("standard", "once")
CODES = ("AA", "AB", "BA", "BB")
ORDERS = ("OO", "OB", "BO", "BB")
AGREE = {"free": (), "first": (0,), "last": (1,), "both": (0, 1)}
FIVE = {"desert-1", "summer-5", "summer-7", "winter-3", "winter-5"}
NINE = {"desert-2", "desert-4", "desert-5", "summer-1", "summer-2", "summer-3", "summer-6", "winter-2", "winter-4"}


def check(cond, message):
    if not cond:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unique(items):
    result = dict(items)
    check(len(items) == len(result), "repeated key")
    return result


def read(path, expected=None):
    data = path.read_bytes()
    check(expected is None or hashlib.sha256(data).hexdigest() == expected, f"input changed: {path.name}")
    return json.loads(data, object_pairs_hook=unique)


def ledger(study, n=None):
    data = read(FOLLOW / study / "results.json", HISTORY.get(study))
    check(data["completed"] is True and data["study"] == study, "requires a closed ledger: " + study)
    jobs = unique([(tuple(v["job"]), v) for v in data["jobs"]])
    check(n is None or len(jobs) == n, "wrong number of jobs: " + study)
    check(all(v["status"] == "completed" for v in jobs.values()), "noncompleted job")
    if study.startswith("fast/"):
        check(data["parameters"]["plan_sha256"] == FAST_PLAN, "different Fastest protocol")
    return jobs, data["parameters"]


def pair_id(row):
    if "replicate" in row:
        return row["track"], row["replicate"]
    return row["track"], row["seed"], row["worker"]


def cohort(panel, generation, qualification):
    """Reapply selection from the paired generations before considering any work."""
    old = panel == "Five"
    pairs = {job[:-1] for job in generation}
    expected = {"Five": FIVE, "Nine": NINE, "Fastest": FIVE | NINE}[panel]
    check(Counter(p[0] for p in pairs) == dict.fromkeys(expected, 40 if old else 8), "generation coverage")
    check(set(generation) == {(*p, r) for p, r in product(pairs, ARMS)}, "paired generations")
    check(old or set(qualification) == pairs, "qualification cohort")
    chosen = {}
    for p in sorted(pairs):
        arms = [generation[*p, r] for r in ARMS]
        a, b = (x["row"] for x in arms)
        for r, row in zip(ARMS, (a, b), strict=True):
            check(pair_id(row) == p and row["scheme" if old else "arm"] == r, "generation label")
            check(row["base_ms"] == a["base_ms"] and row["first_split"] == a["first_split"], "generation mismatch")
        split, saved = a["first_split"], (a["finish_ms"], b["finish_ms"])
        keep = split is not None and all(x["verified"] and x["finish_ms"] > split + 9000 for x in (a, b))
        geometry = source = None
        if not old:
            keep = keep and not any(x["verification"]["strict_violations"] for x in arms)
            q = qualification[p]["qualification"]
            check(pair_id(q) == p and q["base_ms"] == a["base_ms"], "qualification label")
            check(q["eligible"] is bool(keep) and q["eligible"] == bool(q["geometry"]), "eligibility")
            if keep:
                check(q["b"] == split + 1000 and a["source_sha256"] == b["source_sha256"], "qualification cut")
                geometry, source = q["geometry"], a["source_sha256"]
        if keep:
            check(a["input_sha256"] != b["input_sha256"] and max(saved) <= a["base_ms"] + 300, "saved laps")
            chosen[p] = dict(base=a["base_ms"], b=split + 1000, saved=saved, geometry=geometry, source=source)
    check(len(chosen) == {"Five": 122, "Nine": 54}.get(panel, len(chosen)), "selected pairs")
    return chosen


def earlier(panel):
    """Use only the eight-second intact and mixed jobs under starting guidance."""
    decisions = read(LAYOUTS / "ending-choices.json", HISTORY["ending-choices"])
    old = panel == "Five"
    picks = unique([(tuple(d["pair"]), d) for d in decisions["original" if old else "additional"]])
    if old:
        original = read(DATA / "acg-extension/development.json", HISTORY["acg-extension/development"])
        generation = unique([((*pair_id(r), r["scheme"]), {"row": r}) for r in original["rows"] if r["scheme"] in ARMS])
        selected = cohort(panel, generation, None)
        release = read(DATA / "acg-exchange/release.json", HISTORY["acg-exchange/release"])
        check(sum(r["verified"] is True for r in release["rows"]) == release["verified"], "legacy verifier count")
        intact = unique(
            [
                ((*pair_id(r), r["receiver"], {"own": "OO", "exchange": "BB"}[r["mode"]]), {"row": r})
                for r in release["rows"]
                if r["h"] == 8000 and not r["control"]
            ]
        )
        mixed, _ = ledger("placement/switches", 488)
        repeats, _ = ledger("placement/controls", 20)
        selected_controls = [min(p for p in selected if p[0] == t) for t in FIVE]
        check(set(repeats) == {(*p, r, o) for p, r, o in product(selected_controls, ARMS, ("OO", "BB"))}, "controls")
        for k, e in repeats.items():
            legacy, repeat = intact[k]["row"], e["row"]
            check(repeat["order"] == k[-1], "repeated order")
            for field in legacy.keys() - {"wall_ms", "cpu_us", "mode", "control"}:
                check(repeat[field] == legacy[field], f"intact control mismatch in {field}")
            # The repeat is separately metered. Never add it to the menu or charges.
            check(charge(e, selected[k[:-2]]) == charge(intact[k], selected[k[:-2]], legacy=True), "control work")
    else:
        generation, _ = ledger("layouts/generation", 144)
        qualification, _ = ledger("layouts/qualification", 72)
        selected = cohort(panel, generation, qualification)
        recovery, _ = ledger("layouts/recovery", 1296)
        intact = unique(
            [
                ((*key[:3], {"own": "OO", "exchange": "BB"}[key[3]]), e)
                for key, e in recovery.items()
                if key[4:] == (8000, "source")
            ]
        )
        mixed, _ = ledger("layouts/blocks", 216)
    check(not intact.keys() & mixed.keys(), "duplicate intact or mixed job")
    return selected, picks, intact | mixed, None


def fastest():
    # Do not even resolve the other prospective inputs until this public ledger is closed.
    played, params = ledger("fast/play")
    check(digest(DOCS / "fast/protocol.md") == FAST_PLAN, "Fastest protocol changed")
    folder = FOLLOW / "fast"
    decisions = read(folder / "decisions.json", params["decisions_sha256"])
    check(decisions["plan_sha256"] == FAST_PLAN, "decision plan")
    for stage in ("generation", "qualification", "probes"):
        key = stage + "_sha256"
        check(decisions[key] == params[key] == digest(folder / stage / "results.json"), "decision input mismatch")
    generation, _ = ledger("fast/generation", 224)
    qualification, _ = ledger("fast/qualification", 112)
    selected = cohort("Fastest", generation, qualification)
    probes, _ = ledger("fast/probes", 2 * len(selected))
    picks = unique([(tuple(d["pair"]), d) for d in decisions["choices"]])
    return selected, picks, played, probes


@dataclass(frozen=True)
class Branch:
    win: bool
    steps: int
    checks: int = 0

    @property
    def cost(self):
        return self.steps + self.checks


def charge(e, meta, *, legacy=False):
    """Recover traces, actual playback, proposals, commitments and explicit checks."""
    r = e["row"]
    base, cut = meta["base"], meta["b"]
    limit, start = base + 300, cut + 8000
    check((r["base_ms"], r["b"], r["h"]) == (base, cut, 8000), "start, cut or window changed")
    reference = base
    if meta["geometry"] is None:
        frame = r["prefix_ticks"]
    else:
        reference += sum(meta["saved"])
        check((r["guide"], r["guide_ms"], r["guide_sha256"]) == ("source", base, meta["source"]), "starting guide")
        check((r["reference_ticks"], r["limit_ms"]) == (reference, limit), "reference traces or limit")
        hand = r["handoff"]
        frame = hand["frame"]
        check(hand["early"] == (r["terminal"] == "deadline"), "playback deadline")
        check(hand["finished_during_playback"] == (not r["path"] and r["terminal"] == "finish"), "playback finish")
    end, path, stop = r["end_frame"], r["path"], r["terminal"]
    check(cut <= frame <= start < limit and frame <= end <= limit, "timing")
    check(stop in {"finish", "limit", "deadline", "no_candidate"}, "unexpected exit")
    if not path:
        check(frame == end and stop in {"deadline", "finish"}, "unmetered playback exit")
    else:
        check(frame == start and stop != "deadline", "premature search")
        check((stop == "no_candidate") == (end == path[-1]["a"]), "failure timing")
        check(0 <= end - path[-1]["a"] <= 1000 and (stop != "limit" or end == limit), "last commitment")
    proposals = 0
    for i, d in enumerate(path):
        at = start + 1000 * i
        check(d["a"] == at <= end and at < limit, "decision tick")
        check(-1 <= d["index"] < 129 and (d["index"] == -1) == (at == end), "commit decision")
        simulated = d["steps"] - min(1000, end - at)
        check(type(simulated) is int and 129 <= simulated <= 129 * min(4000, limit - at), "proposal work")
        proposals += simulated
    # Path.steps includes each commitment once. Actual driving from zero ends at end.
    steps = reference + end + proposals
    check(steps == r["ticks"] == reference + frame + sum(d["steps"] for d in path), "search work")
    f, won = r["finish_ms"], stop == "finish"
    check((f is not None) == won == (r["input_sha256"] is not None), "finish status")
    check(r["verified"] is (True if won else None) and (not won or f == end), "unverified finish")
    checks = base + 3 * f if won else 0
    if legacy:
        check("verification" not in e and "control" in r and r["control"] is False, "legacy metering")
    else:
        v = e["verification"]
        check(e["acquisition_verifier_calls"] == int(won) and (v is not None) == won, "verification coverage")
        check(e["acquisition_verification_replay_ticks"] == (f or 0), "first replay")
        if won:
            check(v["fresh_process_verified"] is True and v["verifier_calls"] == 1, "fresh verification")
            check(v["verification_replay_ticks"] + f == checks, "fresh replay")
    return Branch(won, steps, checks)


def absolute(arm, order):
    # Count relative ownership as a bit mask. Reversing receivers complements both bits.
    bits = ORDERS.index(order) ^ (3 if arm == "once" else 0)
    check(arm in ARMS, "receiver")
    return CODES[bits]


def grid(panel, p, meta, entries):
    matrix = {r: {} for r in "AB"}
    signs, blocks, draws, prefixes = {}, {}, {}, {}
    streams = set()
    for arm, order in product(ARMS, ORDERS):
        entry = entries[*p, arm, order]
        row = entry["row"]
        check(pair_id(row) == p and row["receiver"] == arm, "wrong branch")
        relative = {"OO": "own", "BB": "exchange"}.get(order, "mixed")
        check(row.get("order", order) == order and row.get("mode", relative) == relative, "mode")
        receiver, code = "AB"[ARMS.index(arm)], absolute(arm, order)
        check(prefixes.setdefault(arm, row["prefix_sha256"]) == row["prefix_sha256"], "receiver prefix")
        check(signs.setdefault(code, row["lock_sha256"]) == row["lock_sha256"], "different planned windows")
        if "block_sha256" in row:
            for i, letter in enumerate(code):
                h = row["block_sha256"][i]
                check(blocks.setdefault((i, letter), h) == h, "absolute block mismatch")
                if "block_donors" in row:
                    check(row["block_donors"][i] == ARMS["AB".index(letter)], "supplier")
        if panel != "Five":
            g = meta["geometry"]
            check(prefixes[arm] == g["cut"][arm]["prefix_sha256"], "qualified prefix")
            if relative != "mixed":
                supplier = ARMS["AB".index(code[0])]
                check(signs[code] == g["windows"]["8000"][supplier] and row["donor"] == supplier, "intact donor")
        streams.add(row["stream"])
        for j, count in enumerate([row["draws"], *(d["draws"] for d in row["path"])]):
            check(draws.setdefault(j, count) == count, "stream alignment")
        legacy = panel == "Five" and relative != "mixed"
        matrix[receiver][code] = charge(entry, meta, legacy=legacy)
    check(len(streams) == 1 and len(set(prefixes.values())) == 2, "different streams or identical openings")
    for u, v in product(CODES, repeat=2):
        same = all(blocks[i, u[i]] == blocks[i, v[i]] for i in (0, 1))
        check(same == (signs[u] == signs[v]), "block equality disagrees with full window")
        check(not same or all(matrix[r][u] == matrix[r][v] for r in "AB"), "identical inputs changed costs")
    return matrix


def rank(row):
    """Rank a borrower by playback status, then the rule's unrounded score."""
    if "handoff" in row:
        hand = row["handoff"]
        if hand["finished_during_playback"]:
            check(not hand["early"], "ambiguous playback")
            return (0, hand["frame"])
        if hand["early"]:
            return (2, 0)
        check(hand["frame"] == row["b"] + 8000, "short live probe")
        geo = row["choice"]["scores"]["source"]
        distance, deficit, heading = geo["distance_m"], geo["signed_deficit_mps"], geo["heading_deg"]
    else:
        check(row["prefix_ticks"] == row["b"] + 8000, "short historical probe")
        geo = row["release"]
        distance, deficit, heading = geo["distance"], geo["speed_deficit"], geo["heading"]
    score = geo["lag"] + 100 * distance + 20 * max(0, deficit) + 5 * heading
    check(math.isfinite(score) and score == geo["value"], "probe score")
    return (1, score)


def choices(p, meta, frozen, entries, probes):
    ranks, extra = [], 0
    for arm in ARMS:
        r = entries[*p, arm, "OB"]["row"]
        if probes is None:
            # The retrospective probes reuse the trace built for each chosen search.
            extra += r["prefix_ticks"] if "prefix_ticks" in r else r["handoff"]["frame"]
        else:
            trial = probes[*p, arm]["row"]
            for field in (
                "track",
                "replicate",
                "receiver",
                "order",
                "base_ms",
                "b",
                "stream",
                "reference_ticks",
                "handoff",
                "choice",
            ):
                check(trial[field] == r[field], "changed probe " + field)
            ticks = meta["base"] + sum(meta["saved"]) + trial["handoff"]["frame"]
            check(ticks == trial["ticks"], "probe trace or playback charge")
            extra += ticks
            r = trial
        ranks.append(rank(r))
    a, b = meta["saved"]
    fast = "A" if a <= b else "B"
    tie = ranks[0] == ranks[1]
    probe = fast if tie else ("B" if ranks[0] < ranks[1] else "A")
    expected = dict(pair=list(p), fast=fast, probe=probe)
    if probes is None:
        check(extra == 2 * (meta["b"] + 8000) and all(x[0] == 1 for x in ranks), "historical probes")
        expected.update(
            starting=meta["base"], cut=meta["b"], saved_A=a, saved_B=b, borrow_A=ranks[0][1], borrow_B=ranks[1][1]
        )
    else:
        expected.update(tie=tie)
    check(frozen == expected, "fixed donor differs")
    return fast, probe, extra


def minima(matrix):
    """Enumerate all sixteen assignments and check against donor-restricted optima."""
    feasible = {k: [] for k in AGREE}
    best = dict.fromkeys(AGREE, 0)
    for left, right in product(CODES, repeat=2):
        a, b = matrix["A"][left], matrix["B"][right]
        count = int(a.win) + int(b.win)
        for key, indices in AGREE.items():
            if any(left[i] != right[i] for i in indices):
                continue
            best[key] = max(best[key], count)
            if count == 2:
                feasible[key].append(a.cost + b.cost)
    costs = {k: min(values, default=None) for k, values in feasible.items()}
    any_success = int(any(branch.win for r in matrix.values() for branch in r.values()))
    for k, indices in AGREE.items():
        # Project successful windows onto common suppliers before adding costs.
        buckets = []
        for opening in "AB":
            groups = defaultdict(list)
            for code, branch in matrix[opening].items():
                if branch.win:
                    groups[tuple(code[i] for i in indices)].append(branch.cost)
            buckets.append({u: min(v) for u, v in groups.items()})
        x, y = buckets
        lower = min((x[u] + y[u] for u in x.keys() & y.keys()), default=None)
        check(lower == costs[k], "disagreement between enumeration and projection")
        check(best[k] == any_success + int(lower is not None), "uncapped ceiling identity")
    return costs, best


def policy(matrix, donor=None, extra=0):
    chosen = [matrix[r][r + (donor or r)] for r in "AB"]
    return dict(finishes=sum(t.win for t in chosen), cost=extra + sum(t.cost for t in chosen))


def panel_cases(panel, selected, picks, entries, probes):
    check(set(selected) == set(picks), "incomplete decisions")
    check(set(entries) == {(*p, r, o) for p, r, o in product(selected, ARMS, ORDERS)}, "wrong attempt grid")
    if probes is not None:
        check(set(probes) == {(*p, r) for p, r in product(selected, ARMS)}, "wrong probes")
    rows = {}
    for p, meta in selected.items():
        matrix = grid(panel, p, meta, entries)
        fast, probe, extra = choices(p, meta, picks[p], entries, probes)
        costs, best = minima(matrix)
        row = dict(
            costs=costs,
            best=best,
            own=policy(matrix),
            fast=policy(matrix, fast),
            probe=policy(matrix, probe, extra),
            donor_fast=fast,
            donor_probe=probe,
            extra=extra,
        )
        for rule in ("fast", "probe"):
            if row[rule]["finishes"] == 2:
                check(costs["last"] is not None and costs["last"] <= row[rule]["cost"], "ending lower bound")
        rows[p] = row
    return rows


def profile(prices, ratio=False):
    """Recount at each distinct finite breakpoint. Equal prices enter together."""
    if ratio:
        prices = [
            {k: Fraction(v, r["free"]) if v is not None else None for k, v in r.items()}
            for r in prices
            if r["free"] is not None
        ]
    levels = sorted({v for r in prices for v in r.values() if v is not None})
    points, negatives, opened = [], [], None
    for level in levels:
        counts = {k: sum(r[k] is not None and r[k] <= level for r in prices) for k in AGREE}
        diff = counts["last"] - counts["first"]
        points.append((level, counts, diff))
        if opened is None and diff < 0:
            opened = level
        if opened is not None and diff >= 0:
            negatives.append((opened, level))
            opened = None
    if opened is not None:
        negatives.append((opened, None))
    gaps = [0, *(g for _, _, g in points)]
    return dict(points=points, intervals=negatives, span=(min(gaps), max(gaps)), n=len(prices))


def summarize(cases):
    rows = list(cases.values())
    prices = [r["costs"] for r in rows]
    both = [c for c in prices if c["first"] is not None and c["last"] is not None]
    pairs = {k: sum(c[k] is not None for c in prices) for k in AGREE}
    totals = {k: sum(r["best"][k] for r in rows) for k in AGREE}
    check(len({totals[k] - pairs[k] for k in AGREE}) == 1, "different uncapped gap")
    cheaper = {k: sum(c[k] < c[j] for c in both) for k, j in (("first", "last"), ("last", "first"))}
    cheaper["tie"] = len(both) - sum(cheaper.values())
    own = {k: sum(r["costs"][k] is not None and r["costs"][k] <= r["own"]["cost"] for r in rows) for k in AGREE}
    baseline = {k: sum(c[k] is not None and c[k] == c["free"] for c in prices) for k in AGREE}
    rules = {}
    for rule in ("fast", "probe"):
        dual = [r for r in rows if r[rule]["finishes"] == 2]
        impossible = sum(r["costs"]["first"] is None for r in dual)
        dearer = sum(r["costs"]["first"] is not None and r["costs"]["first"] > r[rule]["cost"] for r in dual)
        rules[rule] = dict(dual=len(dual), impossible=impossible, dearer=dearer)
    steps = profile(prices)
    multiplier = profile(prices, ratio=True)
    check(multiplier["n"] == pairs["free"], "ratio denominator")
    for curve in (steps, multiplier):
        check(not curve["points"] or curve["points"][-1][1] == pairs, "terminal plateau")
    return dict(
        n=len(rows),
        pairs=pairs,
        totals=totals,
        cheaper=cheaper,
        own=own,
        baseline=baseline,
        rules=rules,
        steps=steps,
        multiplier=multiplier,
    )


def output(panel, rows, summary):
    """Convert already recomputed values to the three published file schemas."""
    cases = []
    for p, r in rows.items():
        old = len(p) == 3
        case = dict(
            panel=panel,
            track=p[0],
            seed=p[1] if old else None,
            worker=p[2] if old else None,
            replicate=None if old else p[1],
            **r["costs"],
        )
        for rule in ("own", "fast", "probe"):
            case[rule + "_charge"] = r[rule]["cost"]
            case[rule + "_joint"] = int(r[rule]["finishes"] == 2)
        cases.append(case)
    cmp = summary["cheaper"]
    common = sum(cmp.values())
    plateau = summary["pairs"]
    n = len(rows)
    split = dict(
        cheaper_first=cmp["first"],
        cheaper_last=cmp["last"],
        equal=cmp["tie"],
        first_only=plateau["first"] - common,
        last_only=plateau["last"] - common,
        neither=n - plateau["last"] - plateau["first"] + common,
    )
    record = dict(
        pairs=n,
        unrestricted=plateau,
        split=split,
        no_premium=summary["baseline"],
        own_cap=summary["own"],
        own_joint=sum(r["own_joint"] for r in cases),
        rules={},
    )
    for rule, counts in summary["rules"].items():
        joint, impossible, dearer = (counts[k] for k in ("dual", "impossible", "dearer"))
        record["rules"][rule] = dict(
            joint=joint, impossible=impossible, dearer=dearer, within=joint - impossible - dearer
        )
    caps = []
    for name, curve in (("steps", summary["steps"]), ("multiple", summary["multiplier"])):
        intervals = [dict(start=str(x), end=None if y is None else str(y)) for x, y in curve["intervals"]]
        record[name] = dict(minimum=curve["span"][0], maximum=curve["span"][1], first_ahead=intervals)
        for start, counts, difference in [(0, dict.fromkeys(AGREE, 0), 0), *curve["points"]]:
            if start:
                caps[-1]["end"] = str(start)
            caps.append(dict(panel=panel, scale=name, start=str(start), end=None, **counts, difference=difference))
    return record, cases, caps


def compare_csv(file, expected):
    """Require each cell including blanks, exact fractions and interval endpoints."""
    with file.open(encoding="utf-8", newline="") as stream:
        actual = csv.DictReader(stream)
        check(actual.fieldnames == list(expected[0]), "header in " + file.name)
        for i, (x, y) in enumerate(zip(actual, expected, strict=True), 2):
            for field, value in y.items():
                check(x[field] == ("" if value is None else str(value)), f"{file.name} line {i} field {field}")
            check(len(x) == len(y), "extra fields in " + file.name)


def verify(complete=True):
    """Rebuild the full requested panels before reading any published work tables."""
    check(digest(DOCS / "layouts/sharing-work-plan.md") == PLAN, "changed work plan")
    panels = ("Five", "Nine", "Fastest") if complete else ("Five", "Nine")
    summaries, cases, caps = {}, [], []
    for panel in panels:
        source = fastest() if panel == "Fastest" else earlier(panel)
        rows = panel_cases(panel, *source)
        result, pair_rows, cap_rows = output(panel, rows, summarize(rows))
        summaries[panel] = result
        cases.extend(pair_rows)
        caps.extend(cap_rows)
    report = read(LAYOUTS / "sharing-work.json")
    expected = dict(plan_sha256=PLAN, panels=summaries)
    check(json.dumps(report, sort_keys=True) == json.dumps(expected, sort_keys=True), "sharing-work.json mismatch")
    compare_csv(LAYOUTS / "sharing-work-cases.csv", cases)
    compare_csv(LAYOUTS / "sharing-work-caps.csv", caps)
    return expected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--earlier", action="store_true", help="require the two-panel edition of the published tables")
    result = verify(complete=not parser.parse_args().earlier)
    for panel, values in result["panels"].items():
        print(panel, values["pairs"], "pairs, all case and cap records matched.")
