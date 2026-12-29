"""Reconstruct the two smaller searches and reciprocal assignments from complete grids.

Each scheduled trial is charged once within a menu. Comparing the projections on
the two ending positions does not assume independent trials. For each pair the
two openings use the same proposal stream. The same data support several rules.
"""

import csv
import io
from collections import Counter, defaultdict
from fractions import Fraction
from statistics import median

import acg_fast_report as fast
import acg_keep_audit as independent
import acg_recipient as recipients
import acg_segments_report as report
import acg_segments_results as grid
from acg_report_io import OUT, csv_text, read, require

FAST = OUT / "fast"
MENUS = ("original", "intersection", "keep1", "keep2", "all")
RULES = ("fast", "keep1", "keep2", "retry1", "retry2")
METRICS = ("finishes", "two", "charged", "cells", "played", "exits")
WEIGHTS = ("pairs", "tracks", "prefixes")
PREFIX = ("A", "B")


def proposals():
    """Use only old records to reconstruct inclusion, histories, faster donor and controls."""
    panels = recipients.source_panels()
    pairs = panels["R0"]
    older = [
        recipients.prefixes(phase, panels[group])
        for phase, group in (("placement/switches", "Five"), ("layouts/blocks", "Nine"))
    ]
    flags, counts = recipients.overlap(older, recipients.prefixes("fast/play", pairs))
    fresh = {p for p, seen in flags.items() if not any(seen)}
    require(len(fresh) == counts["different"] == 12, "unexpected prefix exposure")
    donors = {tuple(d["pair"]): d["fast"] for d in read(FAST / "decisions.json")["choices"]}
    require(donors == {p: "B" if q.saved[1] < q.saved[0] else "A" for p, q in pairs.items()}, "recorded donor")
    previous = {}
    for key, entry in fast.index(read(FAST / "play/results.json")).items():
        name, relative = key[2:]
        own = grid.CODE[name]
        word = "".join((own if x == "O" else "BA"[PREFIX.index(own)]) * 2 for x in relative)
        row = grid.reduced(entry)
        require(word == "".join(grid.CODE[d] * 2 for d in row["block_donors"]), "incorrect anchor")
        require((*key[:3], word) not in previous, "repeated anchor")
        previous[*key[:3], word] = row
    require(set(previous) == {(*p, a, w) for p in pairs for a in grid.CODE for w in grid.ANCHORS}, "missing anchors")
    return pairs, previous, fresh


def align(pairs, previous, additions):
    """Combine absolute words, guarding the original labels and paired design."""
    require(not previous.keys() & additions.keys(), "prior outcome overwritten")
    complete = previous | additions
    require(set(complete) == {(*p, a, w) for p in pairs for a in grid.CODE for w in grid.WINDOWS}, "incomplete grid")
    return {p: {o: {w: complete[*p, a, w] for w in grid.WINDOWS} for a, o in grid.CODE.items()} for p in pairs}


def fresh_inputs():
    pairs, former, unseen = proposals()
    extra = {k: grid.reduced(e) for k, e in fast.index(read(FAST / "segments/results.json")).items()}
    rows = align(pairs, former, extra)
    cases = grid.analyse(pairs, rows)
    require(
        Counter(c["group"] for c in cases.values()) == dict(zip(grid.GROUPS, (7, 24, 28, 10), strict=True)),
        "original strata",
    )
    require(len(cases) == 69 and len({p[0] for p in cases}) == 12, "Fresh cohort changed")
    require(len({q["prefix"] for q in cases.values()}) == 18, "Standard grouping")
    return cases, rows, unseen


def nine_inputs():
    pairs, rows = grid.inputs()
    return grid.calculate(pairs, rows), rows


def keep(arm):
    menus = {
        "original": set(grid.ANCHORS),
        "intersection": {w for w in grid.WINDOWS if w[:2] == arm * 2},
        "keep1": {w for w in grid.WINDOWS if w[0] == arm},
        "keep2": {w for w in grid.WINDOWS if w[1] == arm},
        "all": set(grid.WINDOWS),
    }
    same = menus["intersection"] & menus["original"]
    require(len(same) == 2 and all((menus["original"] & menus[k]) == same for k in ("keep1", "keep2")), "anchor leak")
    require(menus["intersection"] == menus["keep1"] & menus["keep2"], "bad common set")
    return menus


def outcome(row):
    return int(row["finish_ms"] is not None)


def borrowed(row):
    if "actual_borrowed_ticks" in row:
        return row["actual_borrowed_ticks"]
    # The early Nine ledger recorded whole windows, including incomplete exposures.
    require(row["mode"] in ("own", "exchange"), "unknown partial playback")
    return row["handoff"]["frame"] - row["b"] if row["mode"] == "exchange" else 0


def changed(row):
    if "actual_changed_ticks" in row:
        return row["actual_changed_ticks"]
    # None of the fixed-ending rules requests a whole borrowed window.
    require(row["mode"] == "own", "unknown number of changes in incomplete early history")
    return 0


def tally(trials):
    require(trials, "missing attempts")
    return dict(
        cells=len(trials),
        played=sum(r["handoff"]["frame"] - r["b"] for r in trials),
        exits=sum(r["handoff"]["frame"] < r["b"] + 8000 for r in trials),
        borrowed=sum(map(borrowed, trials)),
        early=sum(r["terminal"] == "deadline" for r in trials),
        checks=sum(grid.cost(r["base_ms"], r)["replay"] for r in trials),
        charged=sum(sum(grid.cost(r["base_ms"], r).values()) for r in trials),
    )


def maximise(board, name):
    """Choose a shared ending, then the highest scoring retained window per opening."""
    words = {o: sorted(keep(o)[name]) for o in PREFIX}
    trials = [board[o][w] for o in PREFIX for w in words[o]]
    candidates, endings, support = [], [], 0
    for end in ("AA", "AB", "BA", "BB"):
        starts = {o: [w for w in words[o] if w.endswith(end)] for o in PREFIX}
        if not starts["A"] or not starts["B"]:
            require(name == "original" and end[0] != end[1], "missing ending")
            continue
        support += len(starts["A"]) * len(starts["B"])
        chosen = tuple(max(starts[o], key=lambda w: outcome(board[o][w])) for o in PREFIX)
        n = sum(outcome(board[o][w]) for o, w in zip(PREFIX, chosen, strict=True))
        if n == 2:
            endings.append(end)
        candidates.append((-n, chosen))
    value, (a, b) = min(candidates)
    require(support == dict(original=8, intersection=4, keep1=16, keep2=16, all=64)[name], "assignment count")
    require((value == -2) == bool(endings), "bad witness")
    return dict(
        finishes=-value,
        two=int(bool(endings)),
        witness_a=a,
        witness_b=b,
        endings=" ".join(endings),
        choices=support,
        **tally(trials),
    )


def rules(board, donor):
    """Try the two new reciprocal assignments or keep all of Fast's successes."""
    pattern = {"keep1": ("AB", "BA"), "keep2": ("BA", "AB"), "fast": ("AA", "BB")}
    result = {}
    for key in RULES:
        backup = key.startswith("retry")
        choice = "keep" + key[-1] if backup else key
        attempts, scores, actual = [], [], []
        for i, o in enumerate(PREFIX):
            w = pattern[choice][i] + donor * 2
            if backup:
                first = pattern["fast"][i] + donor * 2
                if outcome(board[o][first]):
                    w = first
                else:
                    attempts.append(board[o][first])
            actual.append(w)
            attempts.append(board[o][w])
            scores.append(outcome(board[o][w]))
        require(actual[0][2:] == actual[1][2:] == donor * 2, "unshared ending")
        result[key] = dict(
            finishes=sum(scores),
            two=int(all(scores)),
            a=scores[0],
            b=scores[1],
            word_a=actual[0],
            word_b=actual[1],
            changed=sum(map(changed, attempts)),
            **tally(attempts),
        )
    for n in ("1", "2"):
        retry, first, second = result["retry" + n], result["fast"], result["keep" + n]
        require(
            retry["cells"] == 4 - first["finishes"] and all(retry[s] == max(first[s], second[s]) for s in "ab"),
            "retry changed a banked outcome",
        )
    return result


def toggle(board, i):
    """Change exactly one supplier on a fixed receiver and fixed three other positions."""
    counts = Counter()
    for o in PREFIX:
        for w in grid.WINDOWS:
            if w[i] != o:
                continue
            x = w[:i] + ("B" if o == "A" else "A") + w[i + 1 :]
            counts[outcome(board[o][w]), outcome(board[o][x])] += 1
    require(counts.total() == 16, "incomplete matched comparisons")
    return dict(both=counts[1, 1], own=counts[1, 0], other=counts[0, 1], neither=counts[0, 0])


def evaluate(case, board):
    menus = {key: maximise(board, key) for key in MENUS}
    for k in ("keep1", "keep2"):
        require(menus["intersection"]["finishes"] <= menus[k]["finishes"] <= menus["all"]["finishes"], "menu inclusion")
    for key, target in (("original", case["old"]["34"]), ("all", case["masks"]["34"]["best"])):
        require(menus[key]["finishes"] == target, "different joint result")
    r = rules(board, case["faster"])
    require(
        r["fast"]["finishes"] == case["masks"]["34"]["fast"] and r["fast"]["charged"] == case["masks"]["34"]["charged"],
        "wrong original rule",
    )
    original = set(grid.ANCHORS)
    for o in PREFIX:
        for k in ("keep1", "keep2"):
            w = r[k]["word_" + o.lower()]
            require(w not in original, "reciprocal comparison reused a prior label")
    collisions = {}
    for o in PREFIX:
        by_label = board[o]
        prior = {by_label[w]["lock_sha256"] for w in grid.ANCHORS}
        previous = {by_label[w]["handoff"]["input_sha256"] for w in grid.ANCHORS}
        more = set(grid.WINDOWS) - original
        collisions[o] = dict(
            anchor=sum(by_label[w]["lock_sha256"] in prior for w in more),
            history=sum(by_label[w]["handoff"]["input_sha256"] in previous for w in more),
            reciprocal=sum(by_label[r[k]["word_" + o.lower()]]["lock_sha256"] in prior for k in ("keep1", "keep2")),
            recorded=sum(
                by_label[r[k]["word_" + o.lower()]]["handoff"]["input_sha256"] in previous for k in ("keep1", "keep2")
            ),
        )
    return dict(
        menus=menus,
        rules=r,
        collisions=collisions,
        toggles={s: toggle(board, i) for i, s in enumerate(grid.SLOTS)},
        common=case["masks"][grid.SLOTS]["two"],
    )


def totals(records):
    """Sum the same named numeric columns, leaving witnesses only in the per-pair records."""
    source = list(records)
    return {k: sum(r[k] for r in source) for k, x in source[0].items() if type(x) is int}


def differences(data):
    result = {}
    for k, field in (("menus", "two"), ("rules", "finishes")):
        result[k] = {p: r[k]["keep1"][field] - r[k]["keep2"][field] for p, r in data.items()}
    return result


def sensitivity(values, cases, scale=1):
    """Exact weighting. One per group allows a different pair choice within each prefix."""
    keys = list(values)
    groups = dict(pairs=keys, tracks=[p[0] for p in keys], prefixes=[cases[p]["prefix"] for p in keys])
    weights = {}
    for k, g in groups.items():
        weights[k] = str(grid.rates([values[p] for p in keys], g) / scale)
    prefs, tracks = defaultdict(list), Counter()
    for p in keys:
        prefs[cases[p]["prefix"]].append(values[p])
        tracks[p[0]] += values[p]
    signed = Counter(values.values())
    total = sum(signed[d] * d for d in signed)
    require(total == sum(tracks.values()), "track totals")
    low, high = (sum(f(t) for t in prefs.values()) for f in (min, max))
    require(low <= Fraction(weights["prefixes"]) * len(prefs) * scale <= high, "wrong prefix range")
    return dict(
        n=len(keys),
        win=sum(v > 0 for v in values.values()),
        tie=signed[0],
        loss=sum(v < 0 for v in values.values()),
        total=total,
        low=low,
        high=high,
        weights=weights,
        groups=len(prefs),
        omit={t: total - tracks[t] for t in sorted(tracks)},
    )


def by_group(data, keys):
    sample = [data[p] for p in sorted(keys)]
    out = dict(n=len(sample))
    for kind, entries in (("menus", MENUS), ("rules", RULES)):
        out[kind] = {name: totals(e[kind][name] for e in sample) for name in entries}
    return out


def analysis(cases, rows, unseen=None):
    data = {p: evaluate(q, rows[p]) for p, q in cases.items()}
    numbers = by_group(data, cases)
    paired = differences(data)
    metrics = {k: sensitivity(v, cases, 1 if k == "menus" else 2) for k, v in paired.items()}
    results = {}
    for i in grid.SLOTS:
        toggle_counts = totals(v["toggles"][i] for v in data.values())
        nets = {p: x["toggles"][i]["own"] - x["toggles"][i]["other"] for p, x in data.items()}
        require(sum(toggle_counts.values()) == 16 * len(cases), "matched cells")
        results[i] = dict(**toggle_counts, effect=sensitivity(nets, cases, 16))
    improvements = {}
    for key in ("keep1", "keep2"):
        improvements[key] = dict(
            additional=numbers["menus"][key]["two"] - numbers["menus"]["intersection"]["two"],
            missed=numbers["menus"]["all"]["two"] - numbers["menus"][key]["two"],
        )
    matched = Counter((r["rules"]["keep1"][k], r["rules"]["keep2"][k]) for r in data.values() for k in "ab")
    receivers = dict(both=matched[1, 1], only1=matched[1, 0], only2=matched[0, 1], neither=matched[0, 0])
    require(receivers["only1"] - receivers["only2"] == metrics["rules"]["total"], "recipient totals")
    collisions = totals(r["collisions"][o] for r in data.values() for o in PREFIX)
    subset = {}
    if unseen is not None:
        subset = by_group(data, unseen)
        subset["metrics"] = {
            k: sensitivity({p: v[p] for p in sorted(unseen)}, cases, 1 if k == "menus" else 2)
            for k, v in paired.items()
        }
    by_track = {t: by_group(data, [p for p in cases if p[0] == t]) for t in sorted({p[0] for p in cases})}
    common = Counter(r["common"] for r in data.values())
    require(sum(v["masks"][grid.SLOTS]["best"] == 2 for v in cases.values()) == len(data) - common[0], "common windows")
    # Receiver-level paired changes together with the signed pair differences.
    dist = Counter(paired["rules"].values())
    summary = dict(
        **numbers,
        matched=metrics,
        common={str(k): v for k, v in sorted(common.items())},
        improved=improvements,
        receivers=receivers,
        collisions=collisions,
        deltas={str(k): dist[k] for k in range(-2, 3)},
        unseen=subset,
        tracks=by_track,
        toggles=results,
    )
    return data, summary


def check(summary, cases, pair_rows, cells):
    """Require integer agreement with a separate enumeration from CSV text."""
    audit = independent.verify(*[list(csv.DictReader(io.StringIO(csv_text(series)))) for series in (pair_rows, cells)])
    require(len(cases) == audit["pairs"] == summary["n"], "pair count")
    for k, n in audit["positions"].items():
        require(sum(q["masks"][k]["best"] == 2 for q in cases.values()) == n, "wrong position count")
    for kind, names in (("menus", MENUS), ("rules", RULES)):
        for name in names:
            values = summary[kind][name]
            require({k: values[k] for k in METRICS} == audit[kind][name], f"wrong {kind} {name}")
    m = summary["matched"]["menus"]
    require(audit["matched"] == dict(wins=m["win"], draws=m["tie"], losses=m["loss"]), "wrong primary difference")
    require(
        audit["receivers"] == summary["receivers"] and audit["differences"] == summary["deltas"], "secondary difference"
    )


def series(cases, rows, unseen=None):
    data, summary = analysis(cases, rows, unseen)
    pair_rows, choices, examples = report.export(cases)
    cells, work = report.measures(cases, rows)
    require(len(cells) == 32 * len(cases) and len(choices) == 16 * len(cases), "export coverage")
    totals_all = summary["menus"]["all"]
    require(
        all(
            totals_all[k] == sum(work[p][v] for p in ("Added", "Earlier"))
            for k, v in (("charged", "charged"), ("early", "early"), ("checks", "replay"))
        ),
        "work totals",
    )
    check(summary, cases, pair_rows, cells)
    clashes = report.comparisons(cases, rows)
    details = dict(menus=[], rules=[], effects=[])
    for (t, r), v in data.items():
        key = dict(track=t, replicate=r)
        for kind, names in (("menus", MENUS), ("rules", RULES)):
            for name in names:
                details[kind].append(dict(**key, method=name, **v[kind][name]))
        entry = dict(
            **key,
            common=v["common"],
            primary=v["menus"]["keep1"]["two"] - v["menus"]["keep2"]["two"],
            secondary=v["rules"]["keep1"]["finishes"] - v["rules"]["keep2"]["finishes"],
            neither_seen=int((t, r) in unseen) if unseen is not None else None,
        )
        for pos, c in v["toggles"].items():
            for k, n in c.items():
                entry[k + "_" + pos] = n
        for o, c in v["collisions"].items():
            for k, n in c.items():
                entry[o + "_" + k] = n
        details["effects"].append(entry)
    gaps = {k: [r[f"changes_{k}"] for r in pair_rows] for k in grid.SLOTS}
    summary["slice_differences"] = {s: dict(min=min(v), median=median(v), max=max(v)) for s, v in gaps.items()}
    summary["changes"] = clashes
    return summary, details, (pair_rows, choices, examples, cells, work)
