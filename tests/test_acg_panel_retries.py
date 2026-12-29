"""Counterexamples for retrying according to the initial commitment."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_panel_retries as s


def attempt(status, ticks=70_000):
    f = 10_500 if status == "finish" else None
    return dict(
        h=8000,
        mode="exchange",
        b=1000,
        base_ms=11000,
        reference_ticks=33000,
        ticks=ticks,
        path=[] if status == "deadline" else [{"index": -1 if status == "no_candidate" else 4}],
        terminal=status,
        finish_ms=f,
        verified=True if f else None,
    )


def example():
    # A receiver needs another stream despite an empty initial pool.
    # The other one initially acts, later makes no move, and succeeds on its second retry.
    first = ("winter-2", 0, "standard")
    other = ("winter-2", 0, "once")
    bank = {
        0: {first: attempt("no_candidate"), other: attempt("limit")},
        1: {first: attempt("finish"), other: attempt("no_candidate")},
        2: {other: attempt("finish")},
        3: {},
    }
    return [first, other], bank


class Retry(unittest.TestCase):
    def test_filter_can_lose_a_finish(self):
        keys, bank = example()
        both = s.visit(keys, bank, s.FRESH, False)
        filtered = s.visit(keys, bank, s.FRESH, True)
        d = s.differences(keys, both, filtered)
        self.assertEqual((d["both"], d["default_only"], d["filtered_only"], d["delta"]), (1, 1, 0, -1))
        self.assertEqual(filtered["winners"], {keys[1]: (2, 10500)})
        self.assertEqual(len(both["paid"]) - len(filtered["paid"]), 1)
        self.assertEqual(s.charge(bank[1][keys[0]]), 70000 + 11000 + 3 * 10500)

    def test_traces_and_reserve_before_access(self):
        keys, bank = example()
        r = bank[0][keys[1]]
        expected = 33000 + 9000 + 129 * (2300 + 1300 + 300) + 2300 + 11000 + 3 * 11300
        self.assertEqual(s.reserve(r), expected)
        # Positive first-pass spending is enough to prevent a second full reservation for one case.
        only = s.visit([keys[1]], {0: bank[0]}, s.FRESH, False)
        self.assertEqual(only["cap"], expected)
        self.assertEqual([d["admitted"] for d in only["ledger"]], [1, 0, 0, 0])
        self.assertTrue(all(d["balance"] == d["cost"] + d["remaining"] for d in only["ledger"]))

    def test_charge_guard(self):
        row = attempt("finish")
        row["verified"] = False
        with self.assertRaises(ValueError):
            s.charge(row)

    def test_reporting_with_no_extra_success(self):
        keys = [("winter-" + str(n), 0, r) for n in range(1, 10) for r in ("standard", "once")]
        bank = {i: {k: attempt("no_candidate") for k in keys} for i in range(4)}
        saved = dict.fromkeys(keys, 11000)
        data, cases, log, raw = s.summaries(bank, saved)
        self.assertEqual(len(cases), 18)
        self.assertEqual(len(log), 18 * 5)
        self.assertEqual(len(raw), 9 * 6 * 2)
        self.assertEqual(data["orders"]["123"]["delta"], 0)
        self.assertEqual(data["initial"]["first_empty"]["n"], 18)
        self.assertIn("out of 18", s.report(data, s.tables(data)))


if __name__ == "__main__":
    unittest.main()
