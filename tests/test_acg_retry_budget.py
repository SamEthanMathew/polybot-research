"""Unit tests with fictional paired tasks for conservative budget admission."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_retry_budget as b


def case(i, reason="no_candidate", cost=100000, cut=1000):
    k = ("demo", 7, i, "standard")
    return k, dict(
        track=k[0],
        seed=k[1],
        worker=k[2],
        receiver=k[3],
        b=cut,
        h=8000,
        mode="exchange",
        base_ms=11200,
        terminal=reason,
        finish_ms=11000 if reason == "finish" else None,
        verified=True if reason == "finish" else None,
        ticks=cost,
    )


class WholePass(unittest.TestCase):
    def test_maximal_reserve_and_short_tail(self):
        k, r = case(1)
        # Effective horizons 2500, 1500, 500 plus 2500 played ticks, one replay at acquisition and three in validation.
        maximum = 11200 + 9000 + 129 * 4500 + 2500
        self.assertEqual(b.reserve(r, False), maximum)
        self.assertEqual(b.reserve(r), maximum + 11200 + 3 * 11500)
        f = case(1, "finish", cost=175000)[1]
        self.assertEqual(b.charge(f), 175000 + 11200 + 33000)
        r["ticks"] = b.reserve(r) + 1
        with self.assertRaises(ValueError):
            b.charge(r)

    def test_never_look_ahead(self):
        first = dict([case(1)])

        def forbidden(*args):
            raise AssertionError("called without a reserve")

        r = b.allocation(first, forbidden)
        self.assertEqual(sum(e["admitted"] for e in r["decisions"]), 1)
        self.assertEqual(r["budget"] - r["unused"], 100000)

    def test_charges_early_exits_and_stops_on_success(self):
        first = dict([case(1, "deadline"), case(2), case(3, "finish")])
        opened = []

        def serve(k, index):
            opened.append((k[2], index))
            return case(k[2], "finish")[1]

        r = b.allocation(first, serve, rounds=(3, 2, 1))
        self.assertEqual(opened, [(2, 3)])
        self.assertEqual(r["budget"] - r["unused"], 400000 + 2 * (11200 + 33000))
        self.assertEqual(len(r["decisions"]), 4)

    def test_skip_unaffordable_before_cheaper_call(self):
        hi, r = case(0)
        lo, s = case(1, cut=2000)
        r["ticks"] = b.reserve(r) - s["ticks"]
        seen = []

        def lookup(k, index):
            seen.append(k)
            return s

        allocation = b.allocation({hi: r, lo: s}, lookup)
        self.assertEqual(seen, [lo])
        self.assertEqual(allocation["decisions"][2]["admitted"], 0)
        self.assertEqual(allocation["decisions"][3]["before"], b.reserve(s))

    def test_bad_orders(self):
        a, x = case(1)
        c, y = case(2)
        with self.assertRaises(ValueError):
            b.allocation({a: x, c: y}, None, order=[a, a])
        with self.assertRaises(ValueError):
            b.allocation({a: x}, None, rounds=(3, 3))


if __name__ == "__main__":
    unittest.main()
