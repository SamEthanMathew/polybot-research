"""Reconstruct shareable endings and exact coin probabilities on synthetic pairs."""

import sys
import unittest
from collections import Counter
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_ending_report as e
import acg_sharing as s


class EndingReport(unittest.TestCase):
    def test_all_binary_tables(self):
        # 256 matrices, both choices for each rule. The high count need not reach Last.
        for values in product((False, True), repeat=8):
            m = tuple(tuple(s.Trial(20000 if ok else None, 30000) for ok in row) for row in (values[:4], values[4:]))
            original = {(8000, "source"): ((values[0], values[3]), (values[4], values[7]))}
            p = s.Pair(20100, (20011, 20015), (13, 10), m, original)
            v = dict(starting=20100, saved_A=20011, saved_B=20015, fast="A", borrow_A=20, borrow_B=30, cut=1000)
            data = e.decide(p, s.analyse(p), dict(**v, probe="B"))
            a = values[0] + values[6]
            b = values[1] + values[7]
            self.assertEqual(data["fast_last"]["finishes"], a)
            self.assertEqual(data["probe_last"]["finishes"], b)
            self.assertEqual(data["probe_last"]["probes"], 18000)
            self.assertEqual(data["probe_last"]["replay"], b * 80100)
            self.assertEqual(data["probe_last"]["steps"], 60000)
            self.assertEqual(data["probe_last"]["gain_ms"], 11 * values[1] + 15 * values[7])
            self.assertEqual(data["own"]["probes"], 0)
            self.assertEqual(e.coin_distribution([data]), Counter((a, b)))
            self.assertEqual(e.comparisons(data)["switch_loss"], max(0, a - b))

    def test_coin_distribution_matches_enumeration(self):
        outcomes = [(0, 2), (2, 0), (1, 1), (1, 2), (0, 1)]
        rows = [dict(low=min(p), high=max(p), a_last=dict(finishes=p[0]), b_last=dict(finishes=p[1])) for p in outcomes]
        self.assertEqual(e.coin_distribution(rows), Counter(map(sum, product(*outcomes))))
        rows[0]["high"] = 1
        with self.assertRaises(ValueError):
            e.coin_distribution(rows)


if __name__ == "__main__":
    unittest.main()
