"""Check the exact paired label bootstrap against explicit small examples."""

import unittest
from fractions import Fraction
from itertools import product
from math import ceil

from tools.acg_label_resampling import bootstrap


class LabelCalculation(unittest.TestCase):
    def test_quantiles_against_ordered_draws(self):
        for labels in [[(-2, 1), (3, 2), (3, 2)], [(0, 1), (1, 2), (0, 4), (-4, 6)], [(2, 2)], [(-2, 3), (9, 7)]]:
            for n in range(1, 6):
                values = sorted(
                    Fraction(100 * sum(r[0] for r in sample), sum(r[1] for r in sample))
                    for sample in product(labels, repeat=n)
                )
                targets = [Fraction(k, 40) for k in range(1, 41)]
                result, details = bootstrap(labels, n, targets)
                self.assertEqual(result, [values[ceil(p * len(values)) - 1] for p in targets])
                self.assertEqual(details["ordered_samples"], str(len(values)))
                self.assertEqual(details["distinct_ratios"], len(set(values)))

    def test_reject_invalid_data(self):
        for invalid in [[], [(3, 0)], [(1, -1), (0, 1)]]:
            with self.assertRaises(ValueError):
                bootstrap(invalid, 3)
        with self.assertRaises(ValueError):
            bootstrap([(1, 1)], 0)
        with self.assertRaises(ValueError):
            bootstrap([(1, 1)], 2, [Fraction(21, 20)])
