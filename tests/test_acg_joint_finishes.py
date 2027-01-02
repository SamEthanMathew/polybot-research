"""The fixed first block is a restriction on the menu, not an advance choice of ending."""

import sys
import unittest
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_joint_finishes as joint

COSTS = ((1, 2, 4, 8), (16, 32, 64, 128))


class TestJointFinishes(unittest.TestCase):
    def test_all_tables(self):
        for mask in product((0, 1), repeat=8):
            a, b = mask[:4], mask[4:]
            row = joint.count((a, b), COSTS, "A", "B")
            first = any(any(a[i : i + 2]) and any(b[i : i + 2]) for i in (0, 2))
            last = any(any(a[i::2]) and any(b[i::2]) for i in (0, 1))
            self.assertEqual((row["first"], row["last"]), (first, last))
            self.assertEqual((row["gained"], row["lost"]), (last and not first, first and not last))
            self.assertEqual(row["fast"], a[0] and b[2])
            self.assertEqual(row["probe"], a[1] and b[3])
            self.assertEqual(row["own"], a[0] and b[3])
            self.assertEqual(row["coin_halves"], row["fast"] + row["probe"])
            self.assertEqual(row["keep"], row["fast"] or row["probe"])
            self.assertLessEqual(row["keep"], row["last"])
            self.assertEqual(row["full_steps"], 255)
            self.assertEqual(row["keep_steps"], 195)

    def test_winter_four_exception(self):
        row = joint.count(((1, 0, 0, 1), (0, 0, 0, 1)), COSTS, "B", "B")
        self.assertEqual((row["first"], row["last"], row["keep"]), (1, 1, 0))
        self.assertEqual((row["keep_finishes"], row["own"]), (1, 1))

    def test_stopping_all_orders(self):
        # Compare the paid queries with an independent short-circuit expression.
        # Distinct powers of two in COSTS encode the set of trials paid for.
        def check(bits, faster, code, retry):
            paid = []

            def trial(opening, start, end):
                i, j = "AB".index(opening), joint.WINDOWS.index(start + end)
                paid.append(COSTS[i][j])
                return bits[i][j]

            def possible(donor):
                other = "A" if donor == "B" else "B"
                first, second = (donor, other) if code[1 if donor == faster else 2] else (other, donor)

                def works(car, alternative):
                    return trial(car, car, donor) or (retry and trial(car, alternative, donor))

                return works(first, second) and works(second, first)

            ends = sorted("AB", key=lambda e: e != faster, reverse=bool(code[0]))
            result = possible(ends[0]) or possible(ends[1])
            return int(result), len(paid), sum(paid)

        for mask in product((0, 1), repeat=8):
            bits = mask[:4], mask[4:]
            for faster, code in product("AB", joint.ORDERS):
                last, keep, work = joint.stopping(bits, COSTS, faster, code)
                self.assertEqual((last, work["last_trials"], work["last_stop_steps"]), check(bits, faster, code, True))
                self.assertEqual((keep, work["keep_trials"], work["keep_stop_steps"]), check(bits, faster, code, False))

    def test_restricted_search_can_cost_more(self):
        # B's ending works for both with BB. Requiring A's own start
        # forces testing the other ending as well.
        bits = ((1, 0, 0, 1), (0, 0, 1, 1))
        last, keep, work = joint.stopping(bits, COSTS, "A", (1, 1, 1))
        self.assertEqual((last, keep), (1, 1))
        self.assertEqual((work["last_trials"], work["keep_trials"]), (3, 4))
        self.assertGreater(work["keep_stop_steps"], work["last_stop_steps"])

    def test_inputs_rejected(self):
        example = ((1, 1, 0, 0), (0, 0, 1, 1))
        for args in (
            (example[:1], COSTS, "A", "B"),
            (example, example, "A", "B"),
            (COSTS, COSTS, "B", "B"),
            (example, COSTS, "B", "C"),
        ):
            with self.assertRaises(ValueError):
                joint.count(*args)


if __name__ == "__main__":
    unittest.main()
