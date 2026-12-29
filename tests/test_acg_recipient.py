"""Checks for receiver-only comparisons, overlaps and tie selection."""

import sys
import unittest
from fractions import Fraction
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_recipient as report
from acg_sharing import Pair, Trial


def pair(rows, saved=(1010, 1020)):
    return Pair(
        base=1000,
        saved=saved,
        changes=(5, 10),
        matrix=tuple(tuple(Trial(t, 10 * i + j + 1) for j, t in enumerate(row)) for i, row in enumerate(rows)),
        intact={},
    )


def binary(v):
    return pair([tuple(989 if flag else None for flag in w) for w in [v[:4], v[4:]]])


class Recipients(unittest.TestCase):
    def test_relative_order_and_cancellation(self):
        choices = ((1010, 1020), (1020, 1010), (1010, 1010))
        for saved in choices:
            for u in product((0, 1), repeat=8):
                p = binary(u)
                p.saved = saved
                r = report.effect(p)
                fixed, own, early, late = (7, 0, 2, 1) if saved[1] < saved[0] else (0, 7, 5, 6)
                self.assertEqual(r["donor"], "B" if fixed == 7 else "A")
                self.assertEqual(r["fixed_ms"] is not None, bool(u[fixed]))
                for key, index in zip(report.RULES, (own, early, late), strict=True):
                    self.assertEqual(r[key + "_ms"] is not None, bool(u[index]))
                    self.assertEqual(r[key + "_gain"], (max(saved) - 989) * u[index])
                    self.assertEqual(r[key + "_pair"], (min(saved) - 989) * u[index])
                    self.assertEqual(r[key + "_extra"], (min(saved) - 989) * u[index] * (1 - u[own]))
                    self.assertEqual(r[key + "_faster_start"], u[index])

    def test_timing_ties_failures_and_cost(self):
        p = pair(((975, 960, None, 900), (902, 1002, 965, 943)), (1000, 990))
        r = report.effect(p)
        self.assertEqual((r["fixed_ms"], r["own_ms"], r["early_ms"], r["late_ms"]), (943, 975, None, 960))
        self.assertEqual((r["late_gain"], r["late_pair"], r["late_extra"]), (40, 30, 15))
        self.assertEqual(r["early_cost"], 3)
        self.assertEqual(r["late_cost"], 2 + 1000 + 3 * 960)
        t = report.effects([r])
        self.assertEqual((t["late_over_early"], t["late_over_own"]), (1, 0))
        self.assertEqual(t["own_early_late"], {"101": 1})

    def test_thresholds(self):
        p = pair(((None,) * 4, (None, 1001, 1007, 1001)), (1008, 1007))
        self.assertEqual(report.effect(p)["late_gain"], 0)
        p.saved = (1007, 1008)
        r = report.effect(p)
        self.assertEqual((r["late_gain"], r["late_pair"], r["late_extra"], r["late_faster_start"]), (1, 0, 0, 0))
        p.saved = (1007, 1301)
        self.assertRaises(ValueError, report.effect, p)
        self.assertRaises(ValueError, report.effects, [])

    def test_all_round_zero_ties(self):
        start = binary([0] * 8)
        for v in product((0, 1), repeat=8):
            t = report.transfer(start, binary(v))
            expected = Fraction(sum(v), 4)
            for side in report.SLOTS:
                self.assertEqual(Fraction(t[side + "_mean"]), expected)
                self.assertEqual(t[side + "_ties"], 8)
            h = report.tie_range([t])
            self.assertEqual(h["tie"], 1)
            self.assertLessEqual(h["low"], 0)
            self.assertGreaterEqual(h["high"], 0)

    def test_envelope_over_assignment_subsets(self):
        masks = [
            (0,) * 8,
            (1,) * 8,
            (1, 1, 0, 0, 0, 0, 1, 1),
            (1, 1, 0, 1, 1, 0, 0, 1),
            (1, 0, 1, 0, 0, 1, 0, 1),
            (1, 1, 0, 0, 1, 0, 1, 1),
        ]
        for a, b in product(masks, repeat=2):
            values = {}
            result = report.transfer(binary(a), binary(b))
            for side, bit in (("first", 2), ("last", 1)):
                start = {(i, j): a[i] + a[j + 4] for i, j in product(range(4), repeat=2) if (i ^ j) & bit == 0}
                won = [b[i] + b[j + 4] for (i, j), n in start.items() if n == max(start.values())]
                self.assertEqual(Fraction(result[side + "_mean"]), Fraction(sum(won), len(won)))
                values[side] = won
            all_counts = [last - first for last, first in product(values["last"], values["first"])]
            s = report.tie_range([result])
            self.assertEqual((s["low"], s["high"]), (min(all_counts), max(all_counts)))

    def test_history_cross_roles_and_exact_cut(self):
        a, b, c, d = (("t", 1, "a"), ("t", 1, "b"), ("t", 2, "a"), ("s", 1, "a"))
        groups, h = report.overlap([{1: (a, b)}], {0: (b, a), 1: (a, c), 2: (c, d)})
        self.assertEqual(groups, {0: (True, True), 1: (True, False), 2: (False, False)})
        self.assertEqual(h["overlap"], 2)
        self.assertEqual(h["B"], dict(prefixes=3, repeated=1, pairs=1))


if __name__ == "__main__":
    unittest.main()
