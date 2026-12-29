"""Compare common-block choices with advance, retrospective and stream-dependent information."""

from collections import Counter
from fractions import Fraction
from itertools import product

import acg_fast_report as fast
import acg_sharing_counts as counts
import acg_streams_margin_audit as independent
from acg_report_io import read, require

WINDOWS = ("AA", "AB", "BA", "BB")
ROUNDS = range(4)
OPENINGS = {"standard": "A", "once": "B"}
SLOTS = {"first": 0, "last": 1}
RULES = ("own", "fast", "probe")
FIXED = ("last", "first", "fast", "probe")
SETS = {"full": range(4), "fresh": range(1, 4)}
PAIRS = list(product(WINDOWS, repeat=2))


def assignment(donor):
    require(donor in ("A", "B"), "bad common ending")
    return ("A" + donor, "B" + donor)


def board(records, pair, k):
    rows = {"A": {}, "B": {}}
    for who in OPENINGS:
        for order in ("OO", "OB", "BO", "BB"):
            job = (*pair, who, order)
            entry = records[job if k == 0 else (*job, k)]
            row = entry["row"]
            code = "".join(OPENINGS[r] for r in row["block_donors"])
            x = OPENINGS[who]
            require(row["receiver"] == who and row["order"] == order, "unexpected job")
            require("".join("O" if c == x else "B" for c in code) == order, "supplier mapping")
            require(code not in rows[x], "repeated assignment")
            rows[x][code] = entry
    require(all(set(row) == set(WINDOWS) for row in rows.values()), "missing cell")
    return rows


def score(bits, faster, probe):
    """Enumerate the sixteen labelled choices, then filter by each agreement."""
    successes = {j: bits["A"][j[0]] + bits["B"][j[1]] for j in PAIRS}
    values = dict(
        free=max(successes.values()),
        both=max(successes[w, w] for w in WINDOWS),
        own=successes["AA", "BB"],
        late=successes["AB", "BA"],
        early=successes["BA", "AB"],
        borrowed=successes["BB", "AA"],
        fast=successes[assignment(faster)],
        probe=successes[assignment(probe)],
        coin=Fraction(sum(successes[assignment(d)] for d in "AB"), 2),
        uniform=Fraction(sum(successes.values()), 16),
    )
    for side, slot in SLOTS.items():
        legal = {j: n for j, n in successes.items() if j[0][slot] == j[1][slot]}
        require(len(legal) == 8, "invalid choices")
        top = max(legal.values())
        values[side] = top
        values["n_" + side] = legal
        values["winners_" + side] = [j for j, n in legal.items() if n == top]
        values["k_" + side] = sum(n == 2 for n in legal.values())
        values["p_" + side] = Fraction(values["k_" + side], 8)
    values["direction"] = values["last"] - values["first"]
    require(abs(values["direction"]) <= 1, "invalid ceiling difference")
    values["fast_rescue"] = values["direction"] == 1 and values["fast"] == 2
    return values


def guarantee(rows, indices, rule, fixed):
    """Choose one assignment per pair. Compare with the opposite ceiling separately on every stream."""
    side, rival = ("first", "last") if rule == "first" else ("last", "first")
    feasible = rows[0]["n_" + side] if rule in SLOTS else [assignment(fixed[rule])]
    losses = {j: {r: rows[r]["n_" + side][j] - rows[r][rival] for r in indices} for j in feasible}
    worst = {j: min(d.values()) for j, d in losses.items()}
    value = max(worst.values())
    ties = sorted(j for j, margin in worst.items() if margin == value)
    j = ties[0]
    k = min(r for r in indices if losses[j][r] == value)
    return dict(margin=value, assignment=j, round=k, reply=min(rows[k]["winners_" + rival]), ties=ties)


def compare(boards, faster, probe):
    require(len(boards) == 4, "four rounds required")
    rows = [score(bits, faster, probe) for bits in boards]
    for side in SLOTS:
        top = rows[0]["winners_" + side]
        for row in rows:
            transfer = Fraction(sum(row["n_" + side][j] for j in top), len(top))
            row["transfer_" + side] = transfer
            row["regret_" + side] = row[side] - transfer
    fixed = dict(fast=faster, probe=probe)
    details = {
        label: {rule: guarantee(rows, indices, rule, fixed) for rule in FIXED} for label, indices in SETS.items()
    }
    cells = {w: {v: sum(board[w][v] for board in boards) for v in WINDOWS} for w in "AB"}
    result = dict(
        rounds=rows,
        **details,
        cell_counts=cells,
        changed_cells=sum(n in (1, 2, 3) for line in cells.values() for n in line.values()),
        changed_direction=any(r["direction"] != rows[0]["direction"] for r in rows[1:]),
    )
    require(result == independent.audit_rounds(boards, faster, probe), "alternate margin calculation disagrees")
    for scope, subset in SETS.items():
        for key, data in details[scope].items():
            if scope == "full":
                require(data["margin"] <= details["fresh"][key]["margin"], "adding a round increased the guarantee")
            if key in ("fast", "probe"):
                require(data["margin"] <= details[scope]["last"]["margin"], "restricted choice beats hindsight")
            if key in SLOTS:
                sign = 1 if key == "last" else -1
                require(data["margin"] <= min(sign * rows[i]["direction"] for i in subset), "fixed beats adaptive")
    return result


def charge(entry):
    r = entry["row"]
    total = r["ticks"]
    if r["finish_ms"] is not None:
        direct = r["base_ms"] + 3 * r["finish_ms"]
        require(
            direct
            == entry["acquisition_verification_replay_ticks"] + entry["verification"]["verification_replay_ticks"],
            "inconsistent replay charge",
        )
        total += direct
    return total


def rule_costs(raw, choices, probes):
    policies = dict(own=("AA", "BB"), **{k: assignment(choices[k]) for k in ("fast", "probe")})
    costs = {}
    for rule, codes in policies.items():
        costs[rule] = sum(charge(raw[who][w]) for who, w in zip("AB", codes, strict=True))
    costs["probe"] += probes
    return costs


def measure(raw, decision, probes):
    bits = [
        {w: {v: int(cell["row"]["finish_ms"] is not None) for v, cell in line.items()} for w, line in r.items()}
        for r in raw
    ]
    result = compare(bits, decision["fast"], decision["probe"])
    for k, row in enumerate(result["rounds"]):
        row["cost"] = rule_costs(raw[k], decision, probes)
        row["steps"] = sum(charge(e) for line in raw[k].values() for e in line.values())
        row["probe_steps"] = probes
        row["mask"] = "".join(str(bits[k][o][v]) for o in "AB" for v in WINDOWS)
        grid = [[bits[k][o][v] for v in WINDOWS] for o in "AB"]
        summary = counts.profile(grid, decision["fast"], decision["probe"])
        for side in SLOTS:
            require(row[side] == summary[side] and row["k_" + side] == summary[side + "_two"], "count identity")
        row["profile"] = summary
    return result


def collect(old, new, decisions, probes):
    pairs = sorted(decisions)
    require(len(old) == 8 * len(pairs) and len(new) == 3 * len(old) and len(probes) == len(pairs) * 2, "sizes")
    result = {}
    for p in pairs:
        raw = [board(old if k == 0 else new, p, k) for k in ROUNDS]
        extra = sum(probes[*p, arm]["row"]["ticks"] for arm in OPENINGS)
        result[p] = measure(raw, decisions[p], extra)
    return result


def aggregate(data):
    profiles = list(data.values())
    n = len(profiles)
    require(n, "empty set")
    rows = []
    for k in ROUNDS:
        grid = [p["rounds"][k] for p in profiles]
        keys = (
            "own",
            "late",
            "early",
            "borrowed",
            "free",
            "both",
            "first",
            "last",
            "fast",
            "probe",
            "fast_rescue",
            "k_first",
            "k_last",
            "steps",
            "probe_steps",
        )
        exact = (
            "uniform",
            "coin",
            "transfer_first",
            "transfer_last",
            "regret_first",
            "regret_last",
        )
        totals = {key: sum(row[key] for row in grid) for key in keys}
        moves = Counter(row["direction"] for row in grid)
        require(moves[1] - moves[-1] == totals["last"] - totals["first"], "pair change")
        require(totals["fast_rescue"] <= moves[1], "wrong conditional gains")
        require(totals["k_first"] <= 8 * n and totals["k_last"] <= 8 * n, "choice count")
        profiles_sum = counts.totals([row["profile"] for row in grid])
        rows.append(
            dict(
                round=k,
                **totals,
                **{key: str(sum(row[key] for row in grid)) for key in exact},
                favour_last=moves[1],
                tie=moves[0],
                favour_first=moves[-1],
                percentage_points=str(Fraction(50 * (moves[1] - moves[-1]), n)),
                rule_steps={rule: sum(row["cost"][rule] for row in grid) for rule in RULES},
                successful_cells=sum(totals[m] for m in ("own", "late", "early", "borrowed")),
                count_profile=profiles_sum,
            )
        )
    hist = Counter(n for p in profiles for cells in p["cell_counts"].values() for n in cells.values())
    require(
        sum(hist.values()) == 8 * n
        and sum(k * v for k, v in hist.items()) == sum(row["successful_cells"] for row in rows),
        "four-round coverage",
    )
    stability = dict(
        cell_counts=[hist[i] for i in range(5)],
        changed_cells=sum(p["changed_cells"] for p in profiles),
        changed_direction=sum(p["changed_direction"] for p in profiles),
        flipped=sum({1, -1}.issubset({r["direction"] for r in p["rounds"]}) for p in profiles),
    )
    margins = {}
    for name in SETS:
        margins[name] = {}
        for rule in FIXED:
            histogram = Counter(p[name][rule]["margin"] for p in profiles)
            total = sum(k * v for k, v in histogram.items())
            require(sum(histogram.values()) == n and set(histogram).issubset(range(-2, 3)), "invalid margin")
            margins[name][rule] = dict(total=total, histogram=[histogram[i] for i in range(-2, 3)])
    return dict(pairs=n, rounds=rows, stability=stability, margins=margins)


def compute(audit):
    previous, extra, probes = (
        fast.index(read(fast.FOLDER / phase / "results.json")) for phase in ("play", "streams", "probes")
    )
    frozen = read(fast.FOLDER / "decisions.json")["choices"]
    decisions = {tuple(e["pair"]): e for e in frozen}
    require(len(decisions) == len(frozen) == 69, "frozen choices")
    sample = collect(previous, extra, decisions, probes)
    summary = aggregate(sample)
    overall = summary["rounds"]
    initial = overall[0]
    require(
        tuple(initial[k] for k in ("first", "last", "own", "fast", "probe", "fast_rescue")) == (75, 99, 122, 88, 82, 17)
        and initial["rule_steps"] == dict(own=984590861, fast=862346274, probe=851743180)
        and initial["probe_steps"] == 11786198
        and initial["steps"] == 2189730980,
        "incorrect original results",
    )
    for k in (1, 2, 3):
        entry = audit["rounds"][k]
        require(
            entry["charged"] == overall[k]["steps"] and entry["finishes"] == overall[k]["successful_cells"],
            "inconsistent stream accounting",
        )
        require(overall[k]["probe_steps"] == initial["probe_steps"], "different probes")
    return sample, decisions, summary
