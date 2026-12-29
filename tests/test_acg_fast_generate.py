"""Offline protocol tests without loading any game asset or acquisition ledger."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_fast_generate as g


class FastSearch(unittest.TestCase):
    def test_sample(self):
        self.assertEqual(len(g.PAIRS), 112)
        self.assertEqual(len(set(g.JOBS)), 224)
        self.assertEqual(g.JOBS[0], ("desert-1", 0, "standard"))
        self.assertEqual(g.JOBS[-1], ("winter-5", 7, "once"))
        self.assertFalse({"summer-4", "winter-1", "desert-3"} & set(g.TRACKS))

    def test_guard_both_ways(self):
        increment = 0x6D2B79F5
        for delta in (-99999, 0, 99999):
            p = (882000000 + increment * delta) % 2**32
            out = g.spaced([p], g.PAIRS[:1])[0]
            self.assertEqual(out["generation"], 882000001)
        prior = (882000000 + increment * 100000) % 2**32
        self.assertEqual(g.spaced([prior], g.PAIRS[:1])[0]["generation"], 882000000)

    def test_no_range(self):
        with self.assertRaises(ValueError):
            g.spaced([0], g.PAIRS[:1], span=2**32)

    def test_tail_clipping(self):
        self.assertEqual(g.search_bound(9500, 9000), 130 * 500)
        self.assertEqual(g.search_bound(11400, 9000), 129 * (2400 + 1400 + 400) + 2400)
        with self.assertRaises(AssertionError):
            g.search_bound(8000, 9000)

    def test_charges(self):
        self.assertEqual(g.extra({"base_ms": 24000, "finish_ms": 24001}), 96003)
        self.assertEqual(g.extra({"base_ms": 24000, "finish_ms": None}), 0)
        self.assertEqual(g.reserve(49577, "generation"), 25261194)
        self.assertEqual(g.reserve(49577, "qualification"), 1123294)
        self.assertEqual(g.reserve(49577, "probes"), 199208)
        self.assertEqual(g.reserve(49577, "play"), 20716948)
        with self.assertRaises(ValueError):
            g.reserve(25000, "other")

    def test_winner_and_draws_checked(self):
        key = ("desert-1", 0, "once")
        refs = {key[0]: [25009, 25139]}
        streams = {key[:2]: {"generation": 882000000}}
        count = g.draws(882000000, 25309)[1]
        d = dict(s=0, selected=-1, winners=[0, -1, 0, 0, 0], choices=[0, -1, 0, 0, 0], draws=count)
        row = dict(
            track=key[0],
            replicate=0,
            arm="once",
            stream=882000000,
            cap=g.CAP,
            base_ms=25009,
            ticks=150000,
            terminal="no_candidate",
            draws=count,
            first_split=0,
            finish_ms=None,
            input_sha256=None,
            verified=None,
            decisions=[d],
        )
        data = dict(row=row, verification=None)
        self.assertEqual(g.validate(key, data, streams, refs)["acquisition_verifier_calls"], 0)
        d["draws"] = count - 1
        with self.assertRaises(AssertionError):
            g.validate(key, data, streams, refs)
        d.update(draws=count, selected=0)
        with self.assertRaises(AssertionError):
            g.validate(key, data, streams, refs)


if __name__ == "__main__":
    unittest.main()
