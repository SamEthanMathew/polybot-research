"""Primary and secondary predictions on closed or explicitly fabricated finite grids."""

import itertools
import sys
import unittest
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
from random import Random
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import acg_fast_segments_audit as audit
import acg_keep as k
import acg_keep_report as report
from test_acg_fast_segments_audit import fixture


def fake(yes_a=(), yes_b=()):
    """Invented trials for algorithm tests. Distinct costs give replay errors visibility."""
    return {
        o: {
            w: dict(
                base_ms=12345,
                ticks=i + 50001,
                terminal="finish" if w in good else "limit",
                finish_ms=12340 + i if w in good else None,
                b=1000,
                handoff=dict(frame=9000),
                actual_borrowed_ticks=2000 * sum(a != o for a in w),
                actual_changed_ticks=sum(a != o for a in w),
            )
            for i, w in enumerate(k.grid.WINDOWS)
        }
        for o, good in zip("AB", (set(yes_a), set(yes_b)), strict=True)
    }


class Matched(unittest.TestCase):
    def test_equal_prior_support(self):
        for o in "AB":
            a = k.keep(o)
            self.assertEqual([len(a[x]) for x in k.MENUS], [4, 4, 8, 8, 16])
            self.assertEqual(a["keep1"] & a["keep2"], a["intersection"])
            for name in ("keep1", "keep2"):
                self.assertEqual(a[name] & a["original"], {o * 2 + e for e in ("AA", "BB")})
        for x, y in ((["ABAA"], ["BAAA"]), (["BAAA"], ["ABAA"])):
            board = fake(x, y)
            self.assertEqual(k.maximise(board, "intersection")["two"], 0)
            self.assertEqual(k.maximise(board, "keep1")["two"], int(x == ["ABAA"]))
            self.assertEqual(k.maximise(board, "keep2")["two"], int(x == ["BAAA"]))
            self.assertEqual(k.maximise(board, "all")["two"], 1)
        board = fake(["AAAA"], ["BBBB"])
        self.assertTrue(all(k.maximise(board, m)["finishes"] == 1 for m in k.MENUS))

    def test_exhaustive_vs_projection(self):
        words = k.grid.WINDOWS
        rnd = Random(9007)
        for _ in range(30):
            wins = [set(rnd.sample(words, rnd.randrange(17))) for _ in range(2)]
            board = fake(*wins)
            for m in k.MENUS:
                sets = [k.keep(o)[m] for o in "AB"]
                choices = {
                    x: int(x[0] in wins[0]) + int(x[1] in wins[1])
                    for x in itertools.product(*sets)
                    if x[0][-2:] == x[1][-2:]
                }
                result = k.maximise(board, m)
                self.assertEqual(result["choices"], len(choices))
                self.assertEqual(result["finishes"], max(choices.values()))
                self.assertEqual(choices[result["witness_a"], result["witness_b"]], result["finishes"])
                self.assertEqual((result["two"], result["cells"]), (int(2 in choices.values()), sum(map(len, sets))))

    def test_retries_only_charge_failures(self):
        board = fake(["AAAA", "BAAA"], ["BAAA"])
        scored = k.rules(board, "A")
        self.assertEqual([scored[c]["finishes"] for c in k.RULES], [1, 1, 1, 2, 1])
        self.assertEqual(scored["retry1"]["cells"], 3)
        self.assertEqual(
            scored["retry1"]["charged"], scored["fast"]["charged"] + k.tally([board["B"]["BAAA"]])["charged"]
        )
        self.assertEqual((scored["retry1"]["word_a"], scored["retry1"]["word_b"]), ("AAAA", "BAAA"))
        board = fake(["AABB", "ABBB"], ["BBBB", "BABB"])
        scored = k.rules(board, "B")
        self.assertTrue(all(scored[h]["charged"] == scored["fast"]["charged"] for h in ("retry1", "retry2")))
        self.assertTrue(all(scored[h]["cells"] == 2 for h in k.RULES))

    def test_toggles_compare_only_one_slot(self):
        wins = [[w for w in k.grid.WINDOWS if w[2] == o] for o in "AB"]
        board = fake(*wins)
        for j in range(4):
            out = k.toggle(board, j)
            self.assertEqual(out["own"], 16 if j == 2 else 0)
            self.assertEqual(out["neither"], 0 if j == 2 else 8)

    def test_representatives_and_weights(self):
        pairs = {("summer-1", 0): 1, ("summer-1", 1): -2, ("summer-1", 2): 1, ("winter-1", 1): 1}
        cases = {p: {"prefix": (p[0], int(p[1] > 1))} for p in pairs}
        got = k.sensitivity(pairs, cases, 2)
        self.assertEqual((got["low"], got["high"]), (0, 3))
        self.assertEqual(Fraction(got["weights"]["prefixes"]), Fraction(1, 4))
        self.assertEqual(Fraction(got["weights"]["tracks"]), Fraction(1, 4))
        self.assertEqual(Fraction(got["weights"]["pairs"]), Fraction(1, 8))
        self.assertEqual(got["omit"], {"summer-1": 1, "winter-1": 0})
        self.assertEqual(report.outcome({"total": 0}), "failed")
        self.assertEqual(report.outcome({"total": -2}), "failed")
        self.assertEqual(report.outcome({"total": 1}), "passed")

    def test_earlier_panel_and_exposure(self):
        q, rows = k.nine_inputs()
        summary, maps, parts = k.series(q, rows)
        self.assertEqual(summary["matched"]["menus"]["total"], 3)
        self.assertEqual((summary["matched"]["menus"]["low"], summary["matched"]["menus"]["high"]), (0, 4))
        self.assertEqual((summary["matched"]["rules"]["low"], summary["matched"]["rules"]["high"]), (3, 13))
        self.assertEqual(summary["menus"]["all"]["charged"], 6_080_861_523)
        self.assertEqual(summary["toggles"]["1"]["own"], 364)
        self.assertEqual(summary["toggles"]["1"]["other"], 26)
        self.assertEqual(summary["collisions"], dict(anchor=0, history=0, reciprocal=0, recorded=0))
        self.assertEqual(len(maps["effects"]), 54)
        target = deepcopy(summary)
        target["rules"]["retry2"]["charged"] += 1
        with self.assertRaises(ValueError):
            k.check(target, q, parts[0], parts[3])

    def test_hypothetical_grid_labels(self):
        ref = audit.reference()
        doc = fixture(ref)
        old_read = k.read

        def fake_input(path):
            if path == k.FAST / "segments/results.json":
                return doc
            return old_read(path)

        with patch.object(k, "read", side_effect=fake_input):
            args = k.fresh_inputs()
        checked = audit.audit(doc, ref)
        files, a, b = report.generate(k.nine_inputs(), (*args, checked))
        self.assertNotIn("predicted", a)
        self.assertEqual(len(b["predicted"]), 2)
        self.assertEqual(b["unseen"]["n"], 12)
        self.assertEqual(b["collisions"]["anchor"], 24)
        self.assertEqual(b["collisions"]["history"], 26)
        self.assertEqual(b["collisions"]["reciprocal"], 12)
        self.assertEqual(b["rules"]["retry1"]["cells"], 188)
        self.assertTrue(all(report.TEX / (key + ".tex") in files for key in report.HEAD))
        self.assertIn("A tie fails", files[report.DOC / "fast/segments-report.md"])
        self.assertIn("Exploratory", files[report.DOC / "layouts/keep-report.md"])
        with self.assertRaises(ValueError):
            report.bundle("Fresh", *args, dict(checked, charged=checked["charged"] + 1))

    def test_reject_overlap_and_unknown_changes(self):
        with self.assertRaises(ValueError):
            k.align({}, {"A": 1}, {"A": 1})
        with self.assertRaises(ValueError):
            k.changed({"mode": "exchange"})
        with self.assertRaises(ValueError):
            k.borrowed({"mode": "mixed"})


if __name__ == "__main__":
    unittest.main()
