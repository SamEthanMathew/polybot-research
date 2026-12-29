"""Check stopping certificates using winning pairs, failure witnesses and cell visit counts."""

import sys
import unittest
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from acg_certificate_audit import audit, dominance, histograms

GROUPS = (((0, 1), (2, 3)), ((0, 2), (1, 3)))
ONES = ((1, 1, 1, 1),) * 2
FEES = ((37, 2, 83, 41), (19, 31, 7, 53))


def bounds(wins, fees, groups):
    """Compute the least certificate fee and the largest possible expense."""
    cheapest_yes, cheapest_no, largest = [], [], []
    for columns in groups:
        both = [fees[0][u] + fees[1][v] for u, v in product(columns, repeat=2) if wins[0][u] and wins[1][v]]
        cheapest_yes.extend(both)
        failed = []
        row_max = []
        for r in (0, 1):
            prices = [fees[r][c] for c in columns]
            successes = sum(wins[r][c] for c in columns)
            if successes == 0:
                failed.append(sum(prices))
            # To spend as much as possible, try any losing cell first.
            row_max.append(max(prices) if successes == 2 else sum(prices))
        if failed:
            cheapest_no.append(min(failed))
        # Only two failing rows force this supplier to skip an opening.
        largest.append(max(row_max) if len(failed) == 2 else sum(row_max))
    low = min(cheapest_yes) if cheapest_yes else sum(cheapest_no)
    high = sum(largest) if cheapest_no else max(largest)
    return int(bool(cheapest_yes)), low, high


def visits(wins, groups):
    """Each sibling that could stop the search halves this cell's visit count."""
    for s, cols in enumerate(groups):
        other_works = all(any(row[c] for c in groups[1 - s]) for row in wins)
        for r in (0, 1):
            partner_fails = not any(wins[1 - r][c] for c in cols)
            for c in cols:
                sibling_wins = wins[r][sum(cols) - c]
                yield r, c, 128 >> (other_works + partner_fails + sibling_wins)


def main_path(wins, faster, groups):
    """Run just the stated policy with short-circuit evaluation."""
    seen = []

    def test(r, c):
        seen.append((r, c))
        return wins[r][c]

    yes = any(
        all(any(test(r, groups[s][free]) for free in (r, 1 - r)) for r in (1 - s, s)) for s in (faster, 1 - faster)
    )
    return int(yes), seen


class CertificateTest(unittest.TestCase):
    def test_all_binary_tables(self):
        for bits in product((0, 1), repeat=8):
            wins = (bits[:4], bits[4:])
            for shared, groups in enumerate(GROUPS):
                multiplicities = list(visits(wins, groups))
                for faster in (0, 1):
                    with self.subTest(bits=bits, shared=shared, faster=faster):
                        yes, path = main_path(wins, faster, groups)
                        expected = {"yes": yes}
                        for name, fees in (("cost", FEES), ("trials", ONES)):
                            possible, low, high = bounds(wins, fees, groups)
                            self.assertEqual(yes, possible)
                            expected[name + "_min"] = low
                            expected[name + "_max"] = high
                            expected[name + "_sum"] = sum(fees[r][c] * n for r, c, n in multiplicities)
                            expected[name + "_main"] = sum(fees[r][c] for r, c in path)
                        result = audit(wins, FEES, faster, shared)
                        self.assertEqual(result, expected)
                        self.assertTrue(all(type(v) is int for v in result.values()))
                        bins = histograms(wins, FEES, faster, shared)
                        self.assertEqual(set(bins), {"cost", "trials"})
                        for name, amounts in bins.items():
                            self.assertEqual(sum(amounts.values()), 128)
                            self.assertEqual(min(amounts), result[name + "_min"])
                            self.assertEqual(max(amounts), result[name + "_max"])
                            self.assertEqual(sum(k * n for k, n in amounts.items()), result[name + "_sum"])
                            self.assertIn(result[name + "_main"], amounts)

    def test_distributions_with_skipped_choices(self):
        # One supplier has two successes, each preceded by an optional failed
        # attempt. Trying the other supplier first adds exactly two attempts.
        wins = ((1, 0, 0, 0),) * 2
        expected = {2: 16, 3: 32, 4: 32, 5: 32, 6: 16}
        for shared in (0, 1):
            self.assertEqual(histograms(wins, ONES, 1, shared), {"cost": expected, "trials": expected})

        # B always fails twice per supplier. A costs three if visited.
        wins = (ONES[0], (0,) * 4)
        fees = ((3,) * 4, (5,) * 4)
        expected = {"cost": {20: 32, 23: 64, 26: 32}, "trials": {4: 32, 5: 64, 6: 32}}
        self.assertEqual(histograms(wins, fees, 0, 0), expected)

    def test_dominance_keeps_schedule_fixed_across_pairs(self):
        # First spends 2 or 20 with equal frequency. Last has two free
        # choices, giving 2, 11 or 20 with frequencies 1:2:1.
        fees = ((1, 1, 10, 10),) * 2
        tables = [(ONES, fees, 0), (ONES, fees, 1)]
        self.assertEqual(dominance(tables), 16384 * 5 // 8)
        # In speed order First always spends 2 on one pair and 20 on the
        # other. Only Last schedules with two matching free choices keep up.
        self.assertEqual(dominance(tables, by_speed=True), 16384 // 2)

    def test_single_pair_dominance_from_histograms(self):
        for bits in product((0, 1), repeat=8):
            wins = (bits[:4], bits[4:])
            first, last = [main_path(wins, 0, groups)[0] for groups in GROUPS]
            if first and last:
                a, b = (histograms(wins, FEES, 0, s)["cost"] for s in (0, 1))
                expected = sum(n * m for x, n in a.items() for y, m in b.items() if y <= x)
            else:
                expected = 0 if first else 16384
            self.assertEqual(dominance([(wins, FEES, 1)]), expected)
            self.assertEqual(dominance([(wins, FEES, 1)], by_speed=True), expected)

    def test_dominance_relabels_both_axes(self):
        wins = ((0, 1, 0, 1), (0, 0, 0, 1))
        relabelled_wins = ((1, 0, 0, 0), (1, 0, 1, 0))
        relabelled_fees = ((53, 7, 31, 19), (41, 83, 2, 37))
        a = (wins, FEES, 0)
        b = (relabelled_wins, relabelled_fees, 1)
        self.assertEqual(dominance([a, b], by_speed=True), dominance([a]))
        self.assertNotEqual(dominance([a, b]), dominance([a]))

    def test_dominance_missing_and_tied_positives(self):
        first_only = ((1, 0, 0, 0), (0, 1, 0, 0))
        last_only = ((1, 0, 0, 0), (0, 0, 1, 0))
        self.assertEqual(dominance([(first_only, ONES, 1)]), 0)
        self.assertEqual(dominance([(last_only, ONES, 1)]), 16384)
        self.assertEqual(dominance([(ONES, ONES, 0)] * 3), 16384)
        self.assertEqual(dominance([(ONES, ONES, 0)] * 2 + [(first_only, ONES, 1)]), 0)

    def test_all_wins_and_unused_orders(self):
        fees = ((1, 2, 3, 4), (5, 6, 7, 8))
        for shared, expected in enumerate(((7, 11), (8, 10))):
            for faster, main in enumerate(expected):
                self.assertEqual(
                    audit(ONES, fees, faster, shared),
                    dict(
                        yes=1,
                        cost_min=6,
                        cost_max=12,
                        cost_sum=128 * 9,
                        cost_main=main,
                        trials_min=2,
                        trials_max=2,
                        trials_sum=128 * 2,
                        trials_main=2,
                    ),
                )

    def test_large_integer_charges(self):
        price = 2**65 + 1
        fees = ((price,) * 4,) * 2
        wins = ((0, 0, 0, 0),) * 2
        result = audit(wins, fees, 0, 1)
        self.assertEqual(result["yes"], 0)
        for statistic in ("min", "max", "main", "sum"):
            trials = 4 * (128 if statistic == "sum" else 1)
            self.assertEqual(result["trials_" + statistic], trials)
            self.assertEqual(result["cost_" + statistic], price * trials)

    def test_reject_bad_shapes(self):
        for table in (None, (), (ONES[0],), ONES * 2, (ONES[0], None), (ONES[0], (0,) * 3), list(ONES), ([1] * 4,) * 2):
            self.assertRaises(ValueError, audit, table, FEES, 0, 1)
            self.assertRaises(ValueError, audit, ONES, table, 0, 1)

    def test_reject_bad_entries_and_flags(self):
        for bad in (None, "1", True, False, 1.0, -1, 2):
            self.assertRaises(ValueError, audit, (ONES[0], (1, 1, 1, bad)), FEES, 0, 1)
            self.assertRaises(ValueError, audit, ONES, FEES, bad, 0)
            self.assertRaises(ValueError, audit, ONES, FEES, 1, bad)
            self.assertRaises(ValueError, histograms, ONES, FEES, bad, 0)
            self.assertRaises(ValueError, dominance, [(ONES, FEES, bad)])
        self.assertRaises(ValueError, dominance, [(ONES, FEES, 0)], 1)
        for bad in (None, "1", True, False, 1.0, -1, 0):
            self.assertRaises(ValueError, audit, ONES, ((bad, 1, 1, 1), FEES[1]), 0, 0)


if __name__ == "__main__":
    unittest.main()
