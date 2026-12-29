"""Pairwise projections and checks for the four two-second blocks on Nine.

The saved windows are labelled by suppliers, including duplicate controls.
A shared subset is a requirement. Choices outside it may also agree.
"""

from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations, product

import acg_segments_math as exhaustive
import acg_sharing as sharing
import acg_trace_report as trace
from acg_fast_report import index
from acg_report_io import OUT, read, require

SLOTS = "1234"
SHARED = tuple("".join(c) for n in range(5) for c in combinations(SLOTS, n))
SIX = tuple(s for s in SHARED if len(s) == 2)
EARLIER = ("", "12", "34", SLOTS)
WINDOWS = tuple(map("".join, product("AB", repeat=4)))
ANCHORS = ("AAAA", "AABB", "BBAA", "BBBB")
CODE = dict(zip(sharing.RECEIVERS, "AB", strict=True))
GROUPS = ("common", "ending", "unresolved", "unavailable")
DATA = OUT / "layouts"


def project(w, shared):
    return "".join(w[int(i) - 1] for i in shared)


def rule(faster, shared):
    return tuple("".join(faster if i in shared else opening for i in SLOTS) for opening in "AB")


def score(bits, faster, shared, menu):
    """Use group sizes to count joint choices. No joint enumeration here."""
    groups = defaultdict(list)
    for w in menu:
        groups[project(w, shared)].append(w)
    successes = [{project(w, shared) for w in menu if bits[o][w]} for o in "AB"]
    best = 2 if successes[0] & successes[1] else int(any(successes))
    choices = two = zero = 0
    witness = None
    for cells in groups.values():
        u, v = (sum(bits[o][w] for w in cells) for o in "AB")
        two += u * v
        zero += (len(cells) - u) * (len(cells) - v)
        choices += len(cells) ** 2
        if bool(u) + bool(v) == best:
            candidate = (
                min(w for w in cells if bits["A"][w] == bool(u)),
                min(w for w in cells if bits["B"][w] == bool(v)),
            )
            witness = candidate if witness is None else min(witness, candidate)
    require(witness is not None and (best == 2) == (two > 0), "missing optimum")
    fast = sum(bits[o][w] for o, w in zip("AB", rule(faster, shared), strict=True))
    require(fast <= best, "pre-search result exceeds bound")
    # Under uniform choice either opening sees every window equally often.
    wins = sum(bits[o][w] for o in "AB" for w in menu)
    require((choices + two - zero) * len(menu) == wins * choices, "marginal finish counts")
    return dict(best=best, two=two, zero=zero, choices=choices, fast=fast, fast_both=int(fast == 2), witness=witness)


def complement(s):
    return "".join(c for c in SLOTS if c not in s)


def requirements(masks):
    """Invert feasible restrictions to find minimal sets of exceptions."""
    possible = [complement(s) for s in SHARED if masks[s]["best"] == 2]
    minimal = sorted(key for key in possible if not any(set(s) < set(key) for s in possible))
    distance = min(map(len, possible), default=None)
    mandatory = "".join(i for i in SLOTS if masks[i]["best"] < 2) if possible else None
    for diff in minimal:
        a, b = masks[complement(diff)]["witness"]
        require(diff == "".join(i for i in SLOTS if project(a, i) != project(b, i)), "minimal witness")
    return dict(distance=distance, mandatory=mandatory, minimal=minimal)


def evaluate(bits, changes, faster):
    require(faster in ("A", "B") and bits.keys() == set("AB"), "bad opening or faster lap")
    for row in bits.values():
        require(row.keys() == set(WINDOWS) and all(type(x) is int and x in (0, 1) for x in row.values()), "bad cells")
    require(len(changes) == 4 and all(type(x) is int and 0 <= x <= 2000 for x in changes), "wrong changes")
    fixed = "".join(s for s, c in zip(SLOTS, changes, strict=True) if not c)
    distinct = tuple(w for w in WINDOWS if project(w, fixed) == "A" * len(fixed))
    for o in "AB":
        wins = {}
        for w in WINDOWS:
            k = project(w, complement(fixed))
            require(wins.setdefault(k, bits[o][w]) == bits[o][w], "identical input yielded different success")
    masks = {k: score(bits, faster, k, WINDOWS) for k in SHARED}
    result = dict(masks=masks, **requirements(masks))
    require(result == exhaustive.analyse(bits, faster), "different results from joint enumeration")
    for s, m in masks.items():
        require(m["choices"] == 2 ** (8 - len(s)), "labelled support")
        if fixed:
            q = score(bits, faster, s, distinct)
            n = 2 ** (2 * len(fixed) - len(set(s) & set(fixed)))
            for k in ("two", "zero", "choices"):
                require(m[k] == q[k] * n, "wrong multiplicity")
            require(m["best"] == q["best"], "different joint feasibility")
        else:
            q = m
        m.update({"distinct_" + k: q[k] for k in ("two", "zero", "choices")})
    old = {s: score(bits, faster, s, ANCHORS)["best"] for s in EARLIER}
    for s, previous in old.items():
        require(masks[s]["best"] >= previous, "an available assignment was lost")
    if old[""] < 2:
        group = "unavailable"
    elif old[SLOTS] == 2:
        group = "common"
    elif old["34"] == 2:
        group = "ending"
    else:
        group = "unresolved"
    return dict(**result, old=old, group=group, identical=fixed, distinct=len(distinct), faster=faster)


def cost(base, row):
    f = row["finish_ms"]
    return dict(ticks=row["ticks"], replay=base + 3 * f if f is not None else 0)


def reduced(item):
    row, check = item["row"], item["verification"]
    limits = row["checkpoint_limits"]
    if row["finish_ms"] is None:
        require(check is None, "unexplained verification on failure")
        count = 0
    else:
        require(check["fresh_process_verified"] and row["verified"], "unverified finishing time")
        require([x + 2000 for x in check["reference_crossings"]] == limits, "wrong checkpoint times")
        bad = [
            dict(checkpoint=i, frame=observed, limit=limit)
            for i, (observed, limit) in enumerate(zip(check["candidate_crossings"], limits, strict=True))
            if observed > limit
        ]
        require(check["strict_violations"] == bad, "strict mismatch")
        count = len(bad)
        require(
            item["acquisition_verification_replay_ticks"] + check["verification_replay_ticks"]
            == row["base_ms"] + 3 * row["finish_ms"],
            "direct replay cost",
        )
    return dict(**row, late_crossings=count)


def earlier_jobs():
    previous = {}
    for (track, i, receiver, kind), item in trace.earlier().items():
        own = CODE[receiver]
        donor = "B" if own == "A" else "A"
        require(kind in sharing.ORDERS, "wrong relative code")
        order = "".join((own if c == "O" else donor) * 2 for c in kind)
        key = track, i, receiver, order
        require(order in ANCHORS and key not in previous, "old code clash")
        previous[key] = reduced(item)
    require(len(previous) == 432, "original searches")
    return previous


def inputs():
    original = earlier_jobs()
    later = index(read(DATA / "segments/results.json"))
    require(len(later) == 1296 and not original.keys() & later.keys(), "new searches")
    complete = original | {k: reduced(v) for k, v in later.items()}
    pairs = sharing.further()
    require(set(complete) == {(*p, name, w) for p in pairs for name in CODE for w in WINDOWS}, "incomplete grid")
    rows = {p: {o: {w: complete[*p, name, w] for w in WINDOWS} for name, o in CODE.items()} for p in pairs}
    for p, pair in pairs.items():
        for o, left in zip("AB", pair.matrix, strict=True):
            for w, t in zip(ANCHORS, left, strict=True):
                row = rows[p][o][w]
                require((row["finish_ms"], row["ticks"]) == (t.finish, t.ticks), "changed original attempt")
    return pairs, rows


def analyse(pairs, rows):
    """Project a full grid, checking each of its original cells against the paired observations."""
    require(pairs and pairs.keys() == rows.keys(), "pair coverage")
    results = {}
    for p, pair in pairs.items():
        jobs = rows[p]
        for arm, original in zip("AB", pair.matrix, strict=True):
            for window, saved in zip(ANCHORS, original, strict=True):
                r = jobs[arm][window]
                require((r["finish_ms"], r["ticks"]) == (saved.finish, saved.ticks), "changed grid anchor")
        earlier = sharing.analyse(pair)
        faster = "A" if pair.saved[0] <= pair.saved[1] else "B"
        changes = jobs["A"]["AAAB"]["between_tape_changes"]
        require((sum(changes[:2]), sum(changes[2:])) == pair.changes, "original ticks")
        bits = {o: {w: int(jobs[o][w]["finish_ms"] is not None) for w in WINDOWS} for o in "AB"}
        q = evaluate(bits, changes, faster)
        for k, prev in zip(EARLIER, ("none", "first", "last", "both"), strict=True):
            require(q["old"][k] == earlier[prev], "original count")
        require(q["old"]["12"] == q["old"][SLOTS], "unrecognised original group")
        for k, result in q["masks"].items():
            choice = rule(faster, k)
            selected = [jobs[o][w] for o, w in zip("AB", choice, strict=True)]
            require(sum(r["finish_ms"] is not None for r in selected) == result["fast"], "rule mismatch")
            charges = [cost(pair.base, r) for r in selected]
            result.update({term: sum(y[term] for y in charges) for term in ("ticks", "replay")})
            result["charged"] = result["ticks"] + result["replay"]
        for k, name in (("", "own"), ("12", "fast_first"), ("34", "fast_last")):
            old = earlier[name]
            new = q["masks"][k]
            require(new["fast"] == (old if not k else old["finishes"]), "original policy")
            if k:
                require((old["steps"], old["replay"]) == (new["ticks"], new["replay"]), "original policy charge")
        ref = jobs["A"]["AAAA"]
        prefix = (p[0], ref["b"], ref["prefix_sha256"])
        q.update(changes=changes, prefix=prefix, saved=pair.saved)
        results[p] = q
    return results


def calculate(pairs, rows):
    results = analyse(pairs, rows)
    require(
        Counter(z["group"] for z in results.values()) == dict(zip(GROUPS, (15, 22, 15, 2), strict=True)), "old strata"
    )
    require(len({z["prefix"] for z in results.values()}) == 19, "Standard openings")
    require(len({p[0] for p in results}) == 9 and len(results) == 54, "track coverage")
    return results


def rates(values, groups):
    n = Counter(groups)
    require(len(values) == len(groups) and n, "empty or inconsistent weights")
    return sum(Fraction(int(v), len(n) * n[g]) for v, g in zip(values, groups, strict=True))


def total(case_rows):
    n = len(case_rows)
    result = {}
    for s in SHARED:
        rows = [c["masks"][s] for c in case_rows]
        fields = (
            "two",
            "zero",
            "choices",
            "distinct_two",
            "distinct_zero",
            "distinct_choices",
            "fast",
            "fast_both",
            "ticks",
            "replay",
            "charged",
        )
        agg = {k: sum(row[k] for row in rows) for k in fields}
        best = [r["best"] for r in rows]
        result[s] = dict(**agg, finishes=sum(best), joint=best.count(2), n=n)
    return result


def compare(cases):
    """Exact fractional rates and matched wins/ties/losses, all at pair level."""
    by_pair = list(cases.values())
    overall = total(by_pair)
    track_ids = [p[0] for p in cases]
    tracks = {t: total([c for p, c in cases.items() if p[0] == t]) for t in sorted(set(track_ids))}
    groups = dict(pairs=list(cases), tracks=track_ids, prefixes=[c["prefix"] for c in by_pair])
    weights, matched = {}, {}
    for k in SIX:
        both = [c["masks"][k]["best"] == 2 for c in by_pair]
        weights[k] = {g: str(rates(both, key)) for g, key in groups.items()}
        gap = [t["masks"]["34"]["best"] - t["masks"][k]["best"] for t in by_pair]
        require(all(abs(d) <= 1 for d in gap), "constraints changed two successes")
        require(sum(gap) == overall["34"]["joint"] - overall[k]["joint"], "joint difference")
        margins = Counter(gap)
        matched[k] = dict(win=margins[1], tie=margins[0], loss=margins[-1])
    prediction = all(overall["34"]["joint"] > overall[k]["joint"] for k in SIX if k != "34")
    return dict(masks=overall, tracks=tracks, weights=weights, matched=matched, predicted_strict_lead=prediction)


def transitions(cases):
    """How did each old pair change when the available menu expanded?"""
    cases = list(cases)
    prior = {}
    for k in EARLIER:
        old = [c["old"][k] for c in cases]
        new = [c["masks"][k]["best"] for c in cases]
        prior[k] = dict(
            original=sum(old),
            previous=old.count(2),
            now=sum(new),
            current=new.count(2),
            gained=sum(i < 2 and j == 2 for i, j in zip(old, new, strict=True)),
        )
        require(prior[k]["current"] == prior[k]["previous"] + prior[k]["gained"], "loss of old joint finish")
    flow = {}
    for group in GROUPS:
        counts = dict(n=0, full=0, both=0, early=0, late=0, neither=0, short=0)
        for case in cases:
            if case["group"] != group:
                continue
            counts["n"] += 1
            free, first, last, full = (case["masks"][k]["best"] == 2 for k in EARLIER)
            if not free:
                counts["short"] += 1
            elif full:
                counts["full"] += 1
            else:
                k = "both" if first and last else "early" if first else "late" if last else "neither"
                counts[k] += 1
        require(2 * counts["n"] == sum(counts.values()), "transition groups overlap")
        flow[group] = counts
    require(sum(g["n"] for g in flow.values()) == len(cases), "missing original group")
    require(sum(g["full"] for g in flow.values()) == prior[SLOTS]["current"], "full matches")
    require(sum(g["early"] + g["both"] + g["full"] for g in flow.values()) == prior["12"]["current"], "first matches")
    require(sum(g["late"] + g["both"] + g["full"] for g in flow.values()) == prior["34"]["current"], "last matches")
    return dict(transition=flow, expanded=prior)


def positions(cases):
    rows = list(cases)
    feasible = [c for c in rows if c["distance"] is not None]
    dist = Counter(c["distance"] for c in feasible)
    require(sum(dist.values()) == len(feasible), "wrong number of feasible pairs")
    mandatory = Counter(c["mandatory"] for c in feasible)
    minima = Counter(s for c in feasible for s in c["minimal"])
    can = Counter(s for c in feasible for s in c["minimal"] if len(s) == c["distance"])
    for s in SHARED:
        require(minima[s] <= sum(c["masks"][complement(s)]["best"] == 2 for c in feasible), "extra feasible group")
    for i in SLOTS:
        require(
            sum(n for s, n in mandatory.items() if i in s) == sum(c["masks"][i]["best"] != 2 for c in feasible),
            "inconsistent mandatory positions",
        )
    require(minima[""] == dist[0], "repeated zero sets")
    return dict(
        feasible=len(feasible),
        distance={str(i): dist[i] for i in range(5)},
        impossible=len(rows) - len(feasible),
        mandatory=dict(mandatory),
        occurrences={s: sum(n for k, n in mandatory.items() if s in k) for s in SLOTS},
        minimal=dict(minima),
        shortest=dict(can),
        multiple_minimal=sum(len(c["minimal"]) > 1 for c in feasible),
        no_mandatory_conflict=mandatory[""] - dist[0],
        distinct=dict(Counter(str(c["distinct"]) for c in rows)),
        identical=dict(Counter(c["identical"] for c in rows)),
    )
