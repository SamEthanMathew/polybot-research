"""Artificial outcomes only. Times are in absolute AA, AB, BA, BB order."""

import sys
import unittest
from itertools import product
from math import inf
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_sharing_times_audit as audit


def compressed(rows, groups):
    return [tuple(min(row[i] or inf for i in group) for row in rows) for group in groups]


def required(targets, options):
    def gap(a, b):
        return max([0] + [y - x for x, y in zip(a, b, strict=True) if x < inf])

    result = max(min(gap(a, b) for b in options) for a in targets)
    return None if result == inf else result


class Replacement(unittest.TestCase):
    def test_missing_openings(self):
        blank = (None,) * 4
        for right, total in ((blank, 0), ((None, 12, None, 21), 1)):
            result = audit.score(blank, right)
            self.assertEqual((result["to_last"], result["to_first"]), (0, 0))
            for key in ("first", "last", "free"):
                self.assertEqual(result[key], total)
                self.assertEqual(result[key + "_fastest"], 0)

    def test_reversal_and_fastest_tie(self):
        a = (20, None, None, None)
        for b, expected in (
            ((None, 22, None, None), (None, 0, 1, 0)),
            ((None, None, 22, None), (0, None, 0, 1)),
            ((None, 22, 22, None), (0, 0, 1, 1)),
        ):
            r = audit.score(a, b)
            self.assertEqual((r["to_last"], r["to_first"], r["first_fastest"], r["last_fastest"]), expected)

    def test_no_compensation_when_incomparable(self):
        r = audit.score((10, 15, 21, 21), (None, 21, None, 10))
        self.assertEqual((r["first"], r["last"]), (2, 2))
        self.assertEqual((r["to_last"], r["to_first"]), (5, 6))
        self.assertEqual((r["first_fastest"], r["last_fastest"]), (0, 0))

    def test_all_two_time_and_failure_patterns_against_compressed_menu(self):
        for cells in product((None, 17, 28), repeat=8):
            rows = cells[:4], cells[4:]
            first = compressed(rows, ((0, 1), (2, 3)))
            last = compressed(rows, ((0, 2), (1, 3)))
            result = audit.score(*rows)
            self.assertEqual(result["to_last"], required(first, last), cells)
            self.assertEqual(result["to_first"], required(last, first), cells)
            best = compressed(rows, (range(4),))[0]
            for key, choices in (("first", first), ("last", last), ("free", [best])):
                self.assertEqual(result[key], max(2 - v.count(inf) for v in choices), cells)
                self.assertEqual(result[key + "_fastest"], int(inf not in best and best in choices), cells)


if __name__ == "__main__":
    unittest.main()
