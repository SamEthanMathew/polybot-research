"""Small counterexamples for the accounting of stock replay requests."""

import sys
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_stock_replays as replay
import acg_stock_report as report


class Stock(unittest.TestCase):
    def setUp(self):
        self.key = "winter-4", 13372, "a" * 64
        self.other = "winter-4", 13372, "c" * 64
        self.counts = Counter({self.key: 3, self.other: 1})
        self.job = ("winter-4", 0)
        self.rows = []
        for key, variant in ((self.key, 0), (self.key, 1), (self.other, 0)):
            self.rows.append(dict(frame=key[1], input_sha256=key[2], answers=[True, False, False], variant=variant))
        self.data = dict(requests=9, worker_ms=330, gjs=18002, verdicts=self.rows)

    def test_repeats(self):
        replay.check_response(self.job, list(self.counts), self.data, self.counts, {self.key: [1, 2], self.other: [1]})
        obs = report.check_group([dict(job=self.job, **self.data)], self.counts, "sha")
        self.assertEqual((obs["groups"], obs["encodings"], obs["successes"], obs["multiple_encodings"]), (2, 3, 4, 1))
        combined = report.summarize({self.key}, [(group, self.counts, obs) for group in ("short", "restarts")])
        total = combined["combined"]
        self.assertEqual((total["previously_checked"], total["groups"], total["additional"]), (1, 2, 1))
        self.assertEqual((total["requests"], total["sum_groups"], total["successes"]), (18, 4, 8))
        self.assertEqual(combined["pairwise"]["short and restarts"], 2)
        self.assertEqual(len(report.files(combined)), 3)

    def test_malformed(self):
        mutations = [
            dict(variant=1),
            dict(answers=[1, 0, 0]),
            dict(answers=[True, True, False]),
            dict(answers=[False, False, False]),
            dict(input_sha256="a" * 63),
            dict(frame=13373),
        ]
        for change in mutations:
            with self.subTest(change=change):
                data = deepcopy(self.data)
                data["verdicts"][0].update(change)
                with self.assertRaises(ValueError):
                    replay.check_response(self.job, list(self.counts), data, self.counts)
        with self.assertRaises(ValueError):
            replay.check_response(self.job, list(self.counts), self.data, self.counts, {self.key: [1], self.other: [1]})
        with self.assertRaises(ValueError):
            report.check_group([dict(job=self.job, **self.data)], Counter({self.key: 4}), "sha")

    def test_empty(self):
        data = dict(gjs=None, worker_ms=0, verdicts=[], requests=0)
        job = ("empty", 0)
        replay.check_response(job, [], data, Counter())
        self.assertEqual(report.check_group([dict(job=job, **data)], Counter(), "sha")["requests"], 0)


if __name__ == "__main__":
    unittest.main()
