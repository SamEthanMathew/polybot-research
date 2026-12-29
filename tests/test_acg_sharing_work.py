"""Check both-finish feasibility at every cost and both saved-lap selection rules."""

import sys
import unittest
from fractions import Fraction
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_sharing_work as work


def sample(left, right):
    costs = (left, right)
    data = tuple(tuple(work.study.Trial(9000 if c else None, c or 123) for c in row) for row in costs)
    intact = {(8000, "source"): tuple((bool(v[0]), bool(v[3])) for v in costs)}
    return work.study.Pair(9200, (9060, 9080), (5, 3), data, intact)


def calculated(a, b, test=100):
    return work.selected(sample(a, b), dict(fast="A", probe="B"), test)


class MatchedCaps(unittest.TestCase):
    def test_all_outcomes(self):
        for mask in range(256):
            a, b = ((1, 4, 2, 8), (3, 6, 5, 2))
            rows = tuple(
                tuple(t if mask & (1 << (4 * i + j)) else 0 for j, t in enumerate(r)) for i, r in enumerate((a, b))
            )
            costs = work.charges(sample(*rows))
            cols = ["AA", "AB", "BA", "BB"]
            for key in work.KEYS:

                def accepts(c, d, key=key):
                    return {"free": True, "first": c[0] == d[0], "last": c[-1] == d[-1], "both": c == d}[key]

                possibilities = [
                    a[i] + b[j] + 72400
                    for i, j in product(range(4), repeat=2)
                    if rows[0][i] and rows[1][j] and accepts(cols[i], cols[j])
                ]
                self.assertEqual(costs[key], min(possibilities, default=None))

    def test_first_last_roles(self):
        row = calculated((1, 0, 0, 0), (0, 40, 5, 5), test=7)
        self.assertEqual(row["free"], 72406)
        self.assertEqual(row["own_charge"], 72406)
        self.assertEqual(row["last"], row["fast_charge"])
        self.assertEqual(row["first"], 72441)
        self.assertEqual(row["probe_charge"], 123 + 36205 + 7)
        report, _ = work.comparisons([row])
        self.assertEqual(report["rules"]["fast"], dict(joint=1, impossible=0, dearer=1, within=0))
        self.assertEqual(report["split"]["cheaper_last"], 1)

    def test_cost_tie_counts_as_attainable(self):
        # Probe uses AB and BB. AA and AB are the cheapest successful First combination.
        row = calculated((5, 1, 0, 0), (0, 6, 0, 1), test=5)
        self.assertEqual((row["last"], row["first"], row["probe_charge"]), (72402, 72407, 72407))
        report, _ = work.comparisons([row])
        self.assertEqual(report["rules"]["probe"]["within"], 1)
        self.assertEqual(report["rules"]["probe"]["dearer"], 0)

    def test_infinite_costs(self):
        rows = [
            calculated((0, 0, 0, 0), (0, 5, 1, 7)),
            calculated((2, 0, 0, 0), (0, 0, 3, 0)),
            calculated((2, 0, 0, 0), (0, 3, 0, 0)),
        ]
        report, curves = work.comparisons(rows)
        self.assertEqual(report["split"]["neither"], 1)
        self.assertEqual(report["no_premium"], dict(free=2, first=1, last=1, both=0))
        self.assertEqual(report["rules"]["fast"]["impossible"], 1)
        self.assertEqual(report["steps"]["first_ahead"], [])
        self.assertEqual(len(curves), 4)

    def test_exact_breakpoints(self):
        rows = [
            dict(free=2, first=3, last=4, both=5),
            dict(free=3, first=7, last=6, both=None),
            dict(free=4, first=6, last=8, both=None),
        ]
        summary, points = work.profile(rows, True)
        self.assertEqual(summary["first_ahead"], [dict(start="3/2", end="2")])
        self.assertEqual(summary["minimum"], -2)
        self.assertEqual(summary["maximum"], 1)
        self.assertEqual(next(p for p in points if p["start"] == "2")["difference"], 1)
        for p in points:
            for k in work.KEYS:
                self.assertEqual(
                    p[k],
                    sum(row[k] is not None and Fraction(row[k], row["free"]) <= Fraction(p["start"]) for row in rows),
                )

    def test_still_infeasible(self):
        r = calculated((1, 0, 0, 0), (0, 1, 0, 0))
        for relative in (True, False):
            z, points = work.profile([r], relative)
            self.assertIsNone(z["first_ahead"][-1]["end"])
            self.assertEqual(points[-1]["difference"], -1)

    def test_separate_first_and_last(self):
        rows = [
            calculated((1, 0, 0, 0), (0, 0, 2, 0)),  # only AA and BA
            calculated((1, 0, 0, 0), (0, 0, 0, 1)),  # neither option suffices
            calculated((1, 3, 4, 0), (0, 0, 0, 1)),  # either option suffices
            calculated((0, 0, 1, 0), (0, 0, 1, 0)),  # BA already works for both
        ]
        self.assertEqual(work.relaxations(rows), (3, 2, 1, 1, 1, Fraction(300, 72402)))
        self.assertEqual(work.relaxations([]), (0, 0, 0, 0, 0, None))

    def test_invalid(self):
        for cost in (0, -4):
            with self.assertRaises(ValueError):
                work.charge(9999, work.study.Trial(None, cost))
        with self.assertRaises(ValueError):
            work.charge(9999, work.study.Trial(10300, 5))


if __name__ == "__main__":
    unittest.main()
