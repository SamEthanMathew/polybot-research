"""Reconstruct answers using only paid queries, including ties and short circuits."""

import sys
import unittest
from collections import Counter
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_certificate as c
import acg_certificate_audit as cross
import acg_certificate_report as report

COST = (1, 2, 4, 8), (16, 32, 64, 128)


class Tests(unittest.TestCase):
    def test_all_tables_distributions_and_certificates(self):
        for f, side, row in product(c.BITS, c.BITS, product(c.BITS, repeat=8)):
            x = tuple(row[:4]), tuple(row[4:])
            verdict, trace, histogram = c.profile(x, COST, f, side)
            self.assertEqual(verdict, cross.audit(x, COST, f, side))
            self.assertEqual(histogram, cross.histograms(x, COST, f, side))
            # The terminal decision must follow from the visited entries alone.
            visited = {(label[0], label[2:4]): label[-1] == "+" for label in trace.split()}
            self.assertEqual(len(visited), verdict["trials_main"])
            for unknown in (False, True):
                supported = [{w[side] for w in c.grid.BLOCKS if visited.get((a, w), unknown)} for a in "AB"]
                self.assertEqual(bool(supported[0] & supported[1]), verdict["yes"])
            self.assertEqual(verdict["trials_min"], 2 if verdict["yes"] else 4)

    def test_no_extra_lookups_after_proof_or_failure(self):
        for side in c.BITS:
            for order in c.ORDERS:
                for response in (1, 0):
                    transcript = []

                    def oracle(row, col, calls=transcript, ans=response):
                        calls.append((row, col))
                        return ans

                    self.assertEqual(c.search(oracle, side, order), response)
                    self.assertEqual(len(transcript), 2 if response else 4)

    def test_main_prefers_recipient_and_stops_before_donor(self):
        w = (1, 1, 0, 0), (0, 0, 0, 1)
        _, trace, _ = c.profile(w, COST, 0, 1)
        self.assertEqual(trace, "B/BA- B/AA- A/AB+ B/BB+")
        _, trace, _ = c.profile(w, COST, 0, 0)
        self.assertEqual(trace, "B/AB- B/AA- A/BA- A/BB-")

    def test_speed_reversal_and_absolute_orders(self):
        for first in c.BITS:
            self.assertEqual({c.relabel(k, first) for k in c.ORDERS}, set(c.ORDERS))
            self.assertEqual(c.relabel(c.main_order(0), first), c.main_order(first))
            for order in c.ORDERS:
                self.assertEqual(c.relabel(c.relabel(order, first), first), order)
                if not first:
                    self.assertEqual(c.relabel(order, first), order)

    def test_simultaneous_breakpoints_and_skipped_branches(self):
        orders = dict.fromkeys(c.ORDERS, (10, 2))
        for by_speed in (False, True):
            first = [("First", 0, orders)]
            for cap, count in ((9, 128**2), (10, 128**2), (11, 0)):
                a = [*first, ("Last", 1, dict.fromkeys(c.ORDERS, (cap, 2)))]
                rows = []
                for t in sorted({0, 10, cap}):
                    rows.append(
                        dict(
                            cap=t,
                            first_main=int(t >= 10),
                            last_main=int(t >= cap),
                            first_uniform=128 * int(t >= 10),
                            last_uniform=128 * int(t >= cap),
                        )
                    )
                result = c.sweep(rows, a, by_speed, "cost")
                self.assertEqual(result["dominates"], count)

    def test_negative_interval_includes_last_integer(self):
        def row(cap, v):
            return dict(cap=cap, **dict.fromkeys(c.MODES, v))

        checks = c.bounds([row(0, 0), row(4, -2), row(9, 3), row(10, -1)])
        for bounds in checks.values():
            self.assertEqual(bounds["negative"], [[4, 8], [10, None]])
            self.assertEqual(bounds["first_min"], 4)

    def test_repeated_prefix_masks_and_distinct_cuts(self):
        # The same input digest at another cut must form a separate group.
        cases = []
        for i, (first, last) in enumerate(((1, 0), (0, 1), (1, 1))):
            for slot, yes in zip(c.SLOTS, (first, last), strict=True):
                cases.append(
                    dict(
                        panel="T",
                        track="X",
                        replicate=i,
                        seed=None,
                        worker=None,
                        cut=int(i == 2),
                        standard_prefix="d",
                        slot=slot,
                        yes=yes,
                        cost_main=5,
                    )
                )
        rows = [dict(cap=k, main=0) for k in (0, 5)]
        self.assertEqual(c.sensitivity(rows, cases, "cost"), dict(n=2, min_equal="0", min_selected=-1, final=[-1, 1]))

    def test_all_published_records_and_trigger_on_incomplete_grid(self):
        files, results = report.compute()
        self.assertEqual(set(results), set(c.PANELS))
        for name, data in results.items():
            self.assertEqual(data["First"]["full"], data["Last"]["full"])
            for key in c.SLOTS:
                self.assertEqual(sum(data[key][f]["n"] for f in ("yes", "no")), c.PANELS[name])
            self.assertIn("orders", data)
        self.assertEqual(results["Five"]["orders"]["cost"]["speed"]["dominates"], 11304)
        extra = results["R0"]["orders"]["weighted"]
        self.assertEqual(extra["prefixes"]["dominates"], 15616)
        self.assertEqual(extra["tracks"]["dominates"], 16384)
        rows = files[report.RESULTS / "certificate-queries.csv"].splitlines()
        self.assertEqual(len(rows), 905)
        self.assertEqual(Counter(r.split(",")[0] for r in rows[1:]), {k: 2 * v for k, v in c.PANELS.items()})
        with self.assertRaises(ValueError):
            c.panel("Five", {}, {})

    def test_global_group_weights_keep_never_solved_groups(self):
        records, appearances = [], []
        for track, f, last in (("x", 1, 0), ("y", 0, 1), ("y", 0, 0), ("z", 0, 0)):
            for s, yes in zip(c.SLOTS, (f, last), strict=True):
                records.append(dict(yes=yes, slot=s, track=track))
                if yes:
                    appearances.append((s, 0, dict.fromkeys(c.ORDERS, (10, 2))))
        info = c.weighted(records, appearances, ("track",))
        self.assertEqual((info["dominates"], info["worst"], info["n"]), (0, "-1/6", 3))
        self.assertEqual(info["witness"]["cap"], 10)
        self.assertEqual(c.weighted(records, appearances, ())["dominates"], 16384)

    def test_invalid_inputs_fail_closed(self):
        full = ((1, 0, 1, 0),) * 2
        for wins, costs in ((full[:1], COST), (COST, COST), (full, full), (full, COST[:1])):
            with self.assertRaises(ValueError):
                c.profile(wins, costs, 0, 1)


if __name__ == "__main__":
    unittest.main()
