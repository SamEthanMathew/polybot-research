"""The borrower with a smaller penalty gets the other solution's ending."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from acg_ending_choices import estimate, select


class EndingChoiceTest(unittest.TestCase):
    def test_loan_direction(self):
        self.assertEqual(select(12000, 13000, 4, 55), dict(fast="A", probe="B"))
        self.assertEqual(select(13000, 12000, 150, 149.99999999), dict(fast="B", probe="A"))

    def test_tied_scores(self):
        self.assertEqual(select(13000, 12000, -1, -1), dict(fast="B", probe="B"))
        self.assertEqual(select(13000, 13000, 2, 2), dict(fast="A", probe="A"))

    def test_incomplete_measurement(self):
        for value in (None, True, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                select(12000, 13000, 0, value)

    def test_formula(self):
        row = dict(lag=-2, distance=0.25, speed_deficit=-1, heading=1, value=28)
        self.assertEqual(estimate(row, True), 28)
        row = dict(lag=-2, distance_m=0.25, signed_deficit_mps=1, heading_deg=1, value=48)
        self.assertEqual(estimate(row, False), 48)
        row["value"] = 47
        with self.assertRaises(ValueError):
            estimate(row, False)


if __name__ == "__main__":
    unittest.main()
