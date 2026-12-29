"""Exact lower envelopes for the fixed 400 pools from extension/weight-plan.md.

Each input line is a candidate's Relaxed score plus w times the increase
to Standard. Floating-point inputs are interpreted as their exact stored
binary rationals. No result of a new search is accessed.
"""

import argparse
import csv
import math
from collections import Counter
from fractions import Fraction

import numpy as np

if __package__:
    from . import acg_penalty_analysis as study
else:
    import acg_penalty_analysis as study

PLAN = "d7068ba0ba7816e683390fa24519963bdd6be93256569b3675ea4f1d0c9ec47f"
SCORES = "a8614b2f21f838f69a44a7c8cedbccb6b85ebda813d7591f92d28ddaf610fed0"
CLOCK = "775ada5fa9e3fd059781d5b8983affdd0c1f6fe8443bb592351728667509f6b7"
WEIGHTS = ("0", "0.001", "0.01", "0.05", "0.10", "0.25", "0.50", "0.75", "1")


def lines(scores):
    """Return a common divisor for the integer form (intercept, slope, index)."""
    # Denominators of finite Python floats are powers of two.
    values = [v for row in scores for v in row if v is not None]
    assert values and all(math.isfinite(v) for v in values)
    scale = max(v.as_integer_ratio()[1] for v in values)

    def units(v):
        n, d = v.as_integer_ratio()
        assert scale % d == 0
        return n * (scale // d)

    terms = []
    for i, (standard, relaxed) in enumerate(scores):
        assert (standard is None) == (relaxed is None)
        if standard is not None:
            terms.append((units(relaxed), units(standard) - units(relaxed), i))
    return scale, terms


def winner(terms, w):
    """Exact minimisation. The second sort key implements stable candidate order."""
    a, b = w.numerator, w.denominator
    return min((k * b + p * a, i) for k, p, i in terms)[1]


def envelope(terms):
    """Find all winners over open intervals of positive width in [0,1].

    Slopes of a lower envelope decrease from left to right. A new line
    entering before the previous one becomes minimal removes that previous
    line. Uniquely winning at a tie point is handled separately by winner().
    """
    slopes = {}
    for k, p, i in terms:
        if p not in slopes or (k, i) < slopes[p]:
            slopes[p] = k, i
    hull = []
    for p in sorted(slopes, reverse=True):
        k, i = slopes[p]
        while hull:
            left, prev_k, prev_p, _ = hull[-1]
            cross = Fraction(k - prev_k, prev_p - p)
            if left is None or left < cross:
                break
            hull.pop()
        hull.append((cross if hull else None, k, p, i))
    intervals = []
    for j, (left, _, _, i) in enumerate(hull):
        lower = max(Fraction(0), left) if j else Fraction(0)
        upper = min(Fraction(1), hull[j + 1][0]) if j + 1 < len(hull) else Fraction(1)
        if lower < upper:
            assert winner(terms, (lower + upper) / 2) == i
            intervals.append((lower, upper, i))
    assert intervals and intervals[0][0] == 0 and intervals[-1][1] == 1
    assert all(a[1] == b[0] for a, b in zip(intervals, intervals[1:], strict=False))
    return intervals


def choice(terms, classes):
    relaxed = classes[winner(terms, 0)]
    standard = classes[winner(terms, 1)]
    assert standard != relaxed
    intervals = envelope(terms)
    first = next((lo for lo, _, i in intervals if classes[i] != relaxed), Fraction(1))
    last = next((hi for _, hi, i in reversed(intervals) if classes[i] != standard), Fraction(0))
    assert first <= last
    middle = {classes[i] for _, _, i in intervals} - {standard, relaxed}
    different = set()
    seen = {}
    for k, p, i in terms:
        if seen.setdefault(classes[i], (k, p)) != (k, p):
            different.add(classes[i])
    answer = dict(
        first_change=float(first),
        last_change=float(last),
        other_choices=len(middle),
        positive_intervals=len(intervals),
        duplicate_score_conflicts=len(different),
    )
    for rule, value, identified in (("relaxed", 0, relaxed), ("standard", 1, standard)):
        best = min(k + value * p for k, p, i in terms)
        runner = min(k + value * p for k, p, i in terms if classes[i] != identified)
        assert runner >= best
        answer[rule + "_margin"] = runner - best
    for name in WEIGHTS:
        w = Fraction(name)
        i = winner(terms, w)
        for lo, hi, expected in intervals:
            if lo < w < hi:
                assert expected == i
        category = "standard" if classes[i] == standard else "relaxed" if classes[i] == relaxed else "other"
        answer["at_" + name] = category
    return answer


def case(row, measured, timing):
    classes = timing["classes"]
    assert len(measured["scores"]) == len(classes) == 129
    assert timing["prefix_sha256"] == measured["prefix_sha256"]
    assert int(row["progress_ms"]) == measured["endpoints"][2]["matched_ms"] - measured["endpoints"][2]["elapsed_ms"]
    scale, terms = lines(measured["scores"])
    assert len(terms) == 129
    result = choice(terms, classes)
    for column, name in enumerate(("standard", "relaxed")):
        gap = result.pop(name + "_margin")
        result[name + "_margin_ms"] = gap / scale
        result[name + "_protected"] = gap > scale
        result[name + "_tied"] = gap == 0
        original = winner(terms, 1 - column)
        changed = classes[original] != classes[timing["refined_winners"][column]]
        assert str(not changed) == row[name + "_unchanged"]
        result[name + "_changed"] = changed
        if gap > scale:
            assert not result[name + "_changed"]
    assert result["at_0"] == "relaxed" and result["at_1"] == "standard"
    return {
        **{k: measured[k] for k in study.ID},
        "one_tick_ahead": int(row["progress_ms"]) == 1,
        **result,
    }


def describe(rows):
    def spread(key):
        return np.quantile([r[key] for r in rows], [0, 0.25, 0.5, 0.75, 1], method="linear").tolist()

    def margin(rule):
        out = {"gap_ms": spread(rule + "_margin_ms")}
        for kind in ("tied", "within_one", "protected"):
            if kind == "within_one":
                group = [r for r in rows if not (r[rule + "_tied"] or r[rule + "_protected"])]
            else:
                group = [r for r in rows if r[rule + "_" + kind]]
            out[kind] = dict(n=len(group), changed=sum(r[rule + "_changed"] for r in group))
        assert sum(out[k]["n"] for k in ("tied", "within_one", "protected")) == len(rows)
        return out

    def at(name):
        counts = Counter(r["at_" + name] for r in rows)
        return {k: counts[k] for k in ("standard", "other", "relaxed")}

    return dict(
        n=len(rows),
        first_change=spread("first_change"),
        last_change=spread("last_change"),
        other_inputs=sum(r["other_choices"] > 0 for r in rows),
        duplicate_score_conflicts=sum(r["duplicate_score_conflicts"] > 0 for r in rows),
        one_tick_ahead=sum(r["one_tick_ahead"] for r in rows),
        one_tick_changes=sum(r["one_tick_ahead"] and r["relaxed_changed"] for r in rows),
        at={w: at(w) for w in WEIGHTS},
        standard=margin("standard"),
        relaxed=margin("relaxed"),
    )


def results():
    assert study.sha(study.PAPER / "weight-plan.md") == PLAN
    assert study.sha(study.OUT / "splits.json") == SCORES and study.sha(study.OUT / "timing.json") == CLOCK

    def key(r):
        return r["track"], int(r["seed"]), int(r["worker"])

    scores = {key(r): r for r in study.read(study.OUT / "splits.json")["rows"]}
    timing = {key(r): r for r in study.read(study.OUT / "timing.json")["rows"]}
    with (study.OUT / "timing_cases.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert set(scores) == set(timing) == set(map(key, rows))
    assert len(rows) == len(scores) == 400
    cases = [case(r, scores[key(r)], timing[key(r)]) for r in rows]
    assert sum(r["relaxed_changed"] for r in cases) == 162 and sum(r["standard_changed"] for r in cases) == 0
    summary = {"all": describe(cases)}
    for tr in study.DEV:
        subset = [r for r in cases if r["track"] == tr]
        assert len(subset) == 80
        summary[tr] = describe(subset)
    return {
        study.OUT / "weight_cases.csv": study.csv_bytes(cases),
        study.OUT / "weight_summary.json": study.json_bytes(summary),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    for path, data in results().items():
        if args.write:
            path.write_bytes(data)
        assert path.read_bytes() == data, path
    print("Checked score lines, margins and switch points on all 400 fixed pools.")
