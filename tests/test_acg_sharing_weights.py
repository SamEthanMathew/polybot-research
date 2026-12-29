"""Small examples for reweighting paired contrasts."""

import sys
import unittest
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_sharing_weights as weights


class ReweightTest(unittest.TestCase):
    def test_per_pair_vs_per_group(self):
        data = {1: (1, 0, -1), 2: (1, 1, 0), 3: (0, -1, 1)}
        self.assertEqual(weights.weighted(data, {k: k for k in data}), (Fraction(100, 3), 0, 0))
        self.assertEqual(weights.weighted(data, {1: "a", 2: "a", 3: "b"}), (25, Fraction(-25, 2), Fraction(25, 2)))

    def test_drop_track_ranges_and_partition(self):
        def example(first, last, both):
            return dict(
                first=2 - first,
                last=2 - last,
                both=2 - both,
                first_conflicts=first,
                last_conflicts=last,
                both_conflicts=both,
                own_first_min=0,
                own=2,
                fast_last=dict(finishes=1),
            )

        pairs = {("A", 1): example(1, 0, 1), ("B", 2): example(0, 1, 1), ("B", 3): example(0, 0, 1)}
        counts, effect, omissions = weights.split(pairs, {k: k for k in pairs})
        self.assertEqual((counts["first_only"], counts["last_only"], counts["whole_only"]), (1, 1, 1))
        self.assertEqual(effect["Pairs"][0], 0)
        self.assertEqual(effect["Tracks"][0], Fraction(25, 2))
        self.assertEqual(effect["Omit low"][0], -25)
        self.assertEqual(effect["Omit high"][0], 50)
        self.assertEqual(omissions["A"][2], -50)

    def test_no_loss_can_include_a_pair_with_just_one_finish(self):
        d = {}
        for i in range(3):
            d[i] = {
                "none": i,
                "first": min(i, 1),
                "last": i,
                "both": min(i, 1),
                "first_conflicts": int(i == 2),
                "last_conflicts": 0,
                "both_conflicts": int(i == 2),
            }
        self.assertEqual(weights.joint_feasibility(d), dict(neither=1, one=1, two=1, both=0, first=0, last=1))

    def test_group_integrity(self):
        with self.assertRaises(ValueError):
            weights.weighted({1: (1, 1, 1)}, {2: "b"})
        with self.assertRaises(ValueError):
            weights.weighted({1: (1, 1, 3)}, {1: "b"})
        with self.assertRaises(ValueError):
            weights.weighted({}, {})


if __name__ == "__main__":
    unittest.main()
