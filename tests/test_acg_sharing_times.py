"""Replacements are separate choices per pair and cannot move time across openings."""
import sys
import unittest
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_sharing_times as times


class CommonTimes(unittest.TestCase):
    def test_all_ternary_matrices(self):
        for r in product((None, 4, 7), repeat=8):
            v = times.compare((r[:4], r[4:]))
            # The only possible finite penalty is three milliseconds.
            self.assertIn(v["to_last"], (0, 3, None))
            self.assertIn(v["to_first"], (0, 3, None))
            self.assertEqual(v["free"], int(any(r[:4])) + int(any(r[4:])))
            if v["first_fastest"]:
                self.assertEqual(v["to_first"], 0)
            if v["last_fastest"]:
                self.assertEqual(v["to_last"], 0)

    def test_transpose_exchanges_delays(self):
        for x in product((None, 11), repeat=4):
            a, b, c, d = x
            v = times.compare((x, (3, 2, 7, 4)))
            w = times.compare(((a, c, b, d), (3, 7, 2, 4)))
            self.assertEqual((v["to_last"], v["to_first"]), (w["to_first"], w["to_last"]))

    def test_exit_and_ties(self):
        missing = (None,) * 4
        for row in (missing, (8, 7, 7, None), (3, 3, 3, 3)):
            result = times.compare((row, missing))
            self.assertEqual((result["to_first"], result["to_last"]), (0, 0))
            self.assertEqual(result["last_fastest"], 0)
        r = times.compare(((3,) * 4,) * 2)
        self.assertEqual((r["first_fastest"], r["last_fastest"]), (1, 1))

    def test_binary_and_timed_reversals(self):
        r = times.compare(((1, None, None, None), (None, 1, None, None)))
        self.assertIsNone(r["to_last"])
        self.assertEqual(r["to_first"], 0)
        v = times.compare(((31129, 31259, None, None), (None, 31227, None, 31393)))
        self.assertEqual((v["first"], v["last"]), (2, 2))
        self.assertEqual((v["to_last"], v["to_first"]), (130, 0))
        w = times.compare(((25140, None, 25284, 25403), (None, None, 25243, 25184)))
        self.assertEqual((w["to_last"], w["to_first"]), (59, 144))

    def test_no_good_result_from_an_invalid_time(self):
        for x in (-1, 0, False, 2.2):
            with self.assertRaises(ValueError):
                times.compare(((1, 2, 3, 4), (x, None, None, 8)))


if __name__ == "__main__":
    unittest.main()
