"""Test every possible two-opening outcome table and the joint timing restriction."""

import sys
import unittest
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_sharing_counts as counts


class AssignmentTest(unittest.TestCase):
    def test_all_binary_patterns(self):
        distribution = {}
        for v in product((0, 1), repeat=8):
            row = counts.profile((v[:4], v[4:]), "A", "B")
            # First shares the high index bit. Last shares the low bit.
            pairs = list(product(range(4), repeat=2))
            for name, mask in (("first", 2), ("last", 1)):
                valid = [(i, j) for i, j in pairs if (i ^ j) & mask == 0]
                n = [v[i] + v[4 + j] for i, j in valid]
                self.assertEqual(len(n), 8)
                self.assertEqual(row[name], max(n))
                self.assertEqual(row[name + "_zero"], n.count(0))
                self.assertEqual(row[name + "_two"], n.count(2))
                self.assertEqual(sum(n), 2 * sum(v))
            delta = row["last_two"] - row["first_two"]
            self.assertEqual(delta, (v[0] - v[3]) * (v[6] - v[5]) + (v[7] - v[4]) * (v[1] - v[2]))
            self.assertEqual(delta, row["last_zero"] - row["first_zero"])
            self.assertEqual(row["win"], row["cross"] + row["one"] + row["either"])
            self.assertEqual(row["one"], row["fast_match"] + row["probe_match"])
            self.assertEqual(row["fast_match"], int(row["one"] and v[0] and v[6]))
            distribution[delta] = distribution.get(delta, 0) + 1
        self.assertEqual(set(distribution), {-2, -1, 0, 1, 2})
        for k in distribution:
            self.assertEqual(distribution[k], distribution[-k])

    def test_cross_only(self):
        bits = ((0, 0, 1, 0), (1, 0, 0, 0))
        r = counts.profile(bits, "B", "A")
        self.assertEqual((r["own"], r["cross"], r["one"], r["either"]), (0, 1, 0, 0))

    def test_timing_and_published_totals(self):
        results = counts.verify()
        t = counts.read(counts.HERE / "sharing-times.json")["panels"]
        for name, d in results.items():
            expected = {"Five/source": 30, "Nine/source": 15, "Nine/standard": 13, "Nine/once": 14, "Fastest/source": 7}
            self.assertEqual(d["joint"], expected[name])
            for auto, which in (("automatic_l", "last"), ("automatic_f", "first")):
                self.assertEqual(d[auto] + d[which + "_matches"], t[name]["to_" + which]["zero"])

    def test_invalid_measurements(self):
        self.assertRaises(ValueError, counts.profile, ((0, 0, 0, 2), (1, 0, 0, 0)), "A", "B")
        self.assertRaises(ValueError, counts.profile, ((0, 0), (1, 0, 0, 0)), "A", "B")
        self.assertRaises(ValueError, counts.profile, ((0, 0, 0, 1), (1, 0, 0, 0)), "A", "X")


if __name__ == "__main__":
    unittest.main()
