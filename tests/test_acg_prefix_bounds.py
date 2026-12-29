"""Check both the range of one-pair selections and the count of ways to attain each difference."""

import sys
import unittest
from collections import Counter
from fractions import Fraction
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import acg_prefix_bounds as bounds


class SelectionTest(unittest.TestCase):
    def test_against_every_selection(self):
        grids = [
            [[1, 0, -1], [0, 1, 1, 1], [0], [1, -1]],
            [[2, -2, 0], [Fraction(-1, 2), Fraction(1, 2), Fraction(-1, 2)]],
            [[-1, 1], [-1, 1]],
            [[0]],
        ]
        for g in grids:
            with self.subTest(g=g):
                selections = [sum(entry) for entry in product(*g)]
                check = bounds.limits(g)
                self.assertEqual(check["low"], str(min(selections)))
                self.assertEqual(check["high"], str(max(selections)))
                self.assertEqual(check["mean"], str(Fraction(sum(selections), len(selections))))
                self.assertEqual(check["counts"], dict(Counter(map(str, selections))))

    def test_retained_vs_adaptive(self):
        extra = bounds.fast.index(bounds.read(bounds.OUT / "fast/streams/results.json"))
        result, margins = bounds.transfer_check(extra)
        self.assertEqual(margins["worst"], {"total": -6, "histogram": [1, 14, 44, 10, 0]})
        self.assertEqual(margins["best"], margins["all_assignments"])
        self.assertEqual(margins["best"]["total"], 9)
        self.assertEqual(margins["lost_by_restricting"], 0)
        for k, (first, low, high, lo, hi) in enumerate(
            ((75, 99, 99, 3, 12), (73, 81, 91, -5, 6), (76, 84, 98, -4, 4), (72, 79, 92, -4, 6))
        ):
            sample = result["R" + str(k)]
            self.assertEqual((sample["first"], sample["last_low"], sample["last_high"]), (first, low, high))
            self.assertEqual(sample["gap"], low - first)
            span = sample["ranges"]["margin"]
            self.assertEqual((span["low"], span["high"]), (str(lo), str(hi)))

    def test_malformed(self):
        for g in ([], [[0], []], [[0.1]], [[True]], [[-3]]):
            with self.assertRaises(ValueError):
                bounds.limits(g)

    def test_misshaped_prefixes(self):
        data = {1: {"effect": 1}, 2: {"effect": -1}}
        for ps in ({1: ("a", "b")}, {1: ("a", "b"), 2: ("c", "b")}):
            with self.assertRaises(ValueError):
                bounds.panel(ps, data)
        cover = {1: ("a", "b"), 2: ("a", "c")}
        sample = bounds.panel(cover, data)
        self.assertEqual(sample["groups"], 1)
        self.assertEqual(sample["selections"], 2)
        self.assertEqual(sample["ranges"]["effect"]["counts"], {"-1": 1, "1": 1})

    def test_first_three_and_fresh_subset(self):
        results = bounds.analyse()
        expected = {
            "Five": (122, 7, "1", "7", 31.2),
            "Nine": (54, 19, "2", "9", 15.6),
            "R0": (69, 18, "3", "12", 17.6),
            "R0 other": (12, 6, "2", "3", None),
        }
        self.assertEqual(results.keys(), expected.keys())
        for group, (n, g, low, high, mean) in expected.items():
            data = results[group]
            self.assertEqual((data["pairs"], data["groups"], data["once_also_standard"]), (n, g, 0))
            span = data["ranges"]["last-first"]
            self.assertEqual((span["low"], span["high"]), (low, high))
            if mean is not None:
                self.assertEqual(round(50 * float(Fraction(span["mean"])) / g, 1), mean)
            for r in data["ranges"].values():
                self.assertEqual(sum(r["counts"].values()), data["selections"])


if __name__ == "__main__":
    unittest.main()
