"""All binary 2 by 4 tables, plus checks for joins and units."""

from __future__ import annotations

import sys
import unittest
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_sharing as analysis


def example(left="0000", right="0000", saved=(9050, 9070), changes=(1, 1)):
    # These are absolute donor names in the order AA, AB, BA, BB.
    matrix = tuple(
        tuple(analysis.Trial(9060 if v == "1" else None, 100 * i + k + 1) for k, v in enumerate(code))
        for i, code in enumerate((left, right))
    )
    intact = {(8000, "source"): tuple((v[0] == "1", v[3] == "1") for v in (left, right))}
    return analysis.Pair(9130, saved, changes, matrix, intact)


class TestSharing(unittest.TestCase):
    def test_all_binary_assignments(self):
        for mask in range(256):
            bits = f"{mask:08b}"
            left, right = bits[:4], bits[4:]
            scores = analysis.analyse(example(left, right))

            def best(groups, rows=(left, right)):
                return max(sum(any(r[j] == "1" for j in g) for r in rows) for g in groups)

            self.assertEqual(scores["none"], best(([0, 1, 2, 3],)))
            self.assertEqual(scores["both"], best(([0], [1], [2], [3])))
            self.assertEqual(scores["first"], best(([0, 1], [2, 3])))
            self.assertEqual(scores["last"], best(([0, 2], [1, 3])))
            last = sorted([int(left[0]) + int(right[2]), int(left[1]) + int(right[3])])
            self.assertEqual([scores["own_first_min"], scores["own_first_max"]], last)
            for key in ("first", "last", "both"):
                self.assertEqual(scores[key + "_conflicts"], scores["none"] - scores[key])

    def test_compatible_projections_do_not_imply_a_common_sequence(self):
        s = analysis.analyse(example("1001", "0110"))
        self.assertEqual((s["none"], s["first"], s["last"], s["both"]), (2, 2, 2, 1))

    def test_neither_receiver_either_receiver_or_both(self):
        for a, b in product((0, 1), repeat=2):
            s = analysis.analyse(example("1" * a + "0" * (4 - a), "0" * (4 - b) + "1" * b))
            self.assertEqual((s["none"], s["both"]), (a + b, max(a, b)))
            self.assertEqual(s["intact"][8000, "source"]["conflicts"], a * b)

    def test_sharing_last_requires_own_first_on_both(self):
        s = analysis.analyse(example("1000", "0010"))
        self.assertEqual(s["first"], 1)
        self.assertEqual(s["last"], 2)
        fast = s["fast_last"]
        self.assertEqual((fast["finishes"], fast["steps"], fast["better"], fast["slower"]), (2, 104, 1, 1))
        self.assertEqual((fast["replay"], fast["gain_ms"]), (2 * (9130 + 3 * 9060), 10))

    def test_time_tie_chooses_standard(self):
        s = analysis.analyse(example("1000", "0100", saved=(9060, 9060)))
        self.assertEqual((s["fast_first"]["tied"], s["fast_last"]["failed"]), (2, 1))
        self.assertEqual(s["fast_last"]["replay"], 9130 + 3 * 9060)

    def test_once_faster_ignores_new_outcomes(self):
        x = analysis.analyse(example("0001", "0100", saved=(9080, 9070)))
        self.assertEqual((x["fast_first"]["finishes"], x["fast_last"]["finishes"]), (0, 0))
        self.assertEqual(x["fast_first"]["steps"], 107)
        self.assertEqual(x["fast_last"]["steps"], 106)

    def test_identical_controls_cannot_give_more_coverage(self):
        for changes in ((0, 1), (1, 0)):
            with self.assertRaisesRegex(ValueError, "duplicate inputs"):
                analysis.analyse(example("0100", changes=changes))
        s = analysis.analyse(example("1010", "0101", changes=(0, 1)))
        self.assertEqual((s["first"], s["last"]), (2, 1))

    def test_solution_guide_matched_to_its_own_results(self):
        x = example("1000", "0001")
        with self.assertRaisesRegex(ValueError, "unavailable guide"):
            analysis.analyse(x, guide="once")
        x.intact[8000, "once"] = x.intact[8000, "source"]
        x.intact[8000, "source"] = ((False, False), (False, False))
        self.assertEqual(analysis.analyse(x, guide="once")["none"], 2)
        with self.assertRaisesRegex(ValueError, "different original controls"):
            analysis.analyse(x, guide="source")

    def test_intact_controls_must_agree(self):
        x = example("1000", "0001")
        x.intact[8000, "source"] = ((True, False), (True, False))
        with self.assertRaisesRegex(ValueError, "different original controls"):
            analysis.analyse(x)
