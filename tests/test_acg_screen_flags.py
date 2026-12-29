"""The three screens must depend only on pre-outcome measurements."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import acg_screen_flags as flags


def job(rep, role="standard", mode="exchange", track="test"):
    return (track, rep, role, mode, 8000)


class HandoffScreens(unittest.TestCase):
    def test_exact_boundary_and_exit(self):
        inputs = {job(0): None, job(1): (300, 300), job(2): (300, 300.0001), job(3): (301, 301)}
        r = flags.compute(inputs)
        self.assertFalse(r[job(0)]["reached"])
        self.assertFalse(any(r[job(0)][rule] for rule in flags.RULES))
        self.assertFalse(any(r[job(1)][rule] for rule in flags.RULES))
        self.assertTrue(r[job(2)]["score"])
        self.assertFalse(r[job(2)]["lag"])
        self.assertFalse(r[job(2)]["rank"])
        self.assertTrue(all(r[job(3)][rule] for rule in flags.RULES))

    def test_count_matched_ties_use_numeric_order_and_receiver(self):
        data = {job(11): (322, 777), job(2, "once"): (-2, 777), job(2): (0, 777), job(0): (0, 500)}
        for source in (data, dict(reversed(list(data.items())))):
            out = flags.compute(source)
            self.assertTrue(out[job(2)]["rank"])
            self.assertEqual(sum(x["boundary_tie"] for x in out.values()), 3)
            self.assertEqual(sum(x["rank"] for x in out.values()), 1)

    def test_batch_separation_and_worker(self):
        data = {job(2): (302, 302), job(2, mode="own"): (1, 900), job(2, track="other"): (30, 980)}
        self.assertTrue(flags.compute(data)[job(2)]["rank"])
        k = ("archived", 8, 2, "once", "own", 3000)
        y = ("archived", 8, 3, "standard", "own", 3000)
        both = flags.compute({y: (400, 900), k: (250, 900)})
        self.assertTrue(both[k]["rank"])
        self.assertFalse(both[y]["rank"])
        self.assertTrue(both[y]["lag"])
        self.assertFalse(both[k]["lag"])

    def test_invalid(self):
        for obs in ((1, 0.5), (4001, 5000), (0, float("inf")), (0, float("nan"))):
            with self.assertRaises(ValueError):
                flags.compute({job(2): obs})


if __name__ == "__main__":
    unittest.main()
