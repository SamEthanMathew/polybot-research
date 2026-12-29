"""Regression checks for guide changes, conflicts and charged work."""

from __future__ import annotations

import sys
import unittest
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import acg_mixed_guides_audit as audit
import acg_mixed_guides_report as report


def matrix(code):
    return tuple(tuple(map(int, part)) for part in (code[:4], code[4:]))


class GuideReportTest(unittest.TestCase):
    def test_every_binary_matrix(self):
        for bits in product((0, 1), repeat=8):
            rows = (bits[:4], bits[4:])
            values = {
                (a, order): v
                for a, row in zip(audit.ARMS, (rows[0], rows[1][::-1]), strict=True)
                for order, v in zip(("OO", "OB", "BO", "BB"), row, strict=True)
            }
            m = report.metrics(rows)
            self.assertEqual(m, audit.ceilings(values))
            counts = report.s.distributions([m])
            self.assertEqual(sum(counts.values()), 1)
            self.assertEqual(counts["first_only"] - counts["last_only"], m["last"] - m["first"])

    def test_absolute_names_on_second_opening(self):
        # Only AB works on either. That is late borrowing on A and early on B.
        v = report.metrics(matrix("01000100"))
        self.assertEqual([v[k] for k in ("OB", "BO", "OO", "BB", "both")], [1, 1, 0, 0, 2])
        self.assertEqual((v["own_first_min"], v["own_first_max"]), (0, 1))

    def test_granting_a_different_guide_for_each_assignment(self):
        trials = dict(source=matrix("10000000"), standard=matrix("00000000"), once=matrix("00001000"))
        outcomes = report.grant_best(trials)
        self.assertEqual(outcomes, matrix("10001000"))
        self.assertEqual(report.metrics(outcomes)["both"], 2)
        self.assertEqual(max(report.metrics(m)["both"] for m in trials.values()), 1)
        del trials["source"]
        with self.assertRaises(ValueError):
            report.grant_best(trials)

    def test_shared_separately_does_not_guarantee_a_whole_plan(self):
        self.assertEqual(report.s.distributions([report.metrics(matrix("10010110"))])["whole_only"], 1)
        self.assertEqual(report.s.distributions([report.metrics(matrix("10000001"))])["overlap"], 1)

    def test_valid_binary_values_and_pairing(self):
        with self.assertRaises(ValueError):
            report.metrics(matrix("10020010"))
        with self.assertRaises(ValueError):
            report.metrics(matrix("11"))
        with self.assertRaises(ValueError):
            report.changes({"A": 1}, {"B": 1})
        self.assertEqual(
            report.changes(dict(enumerate([0, 1, 1, 1, 0])), dict(enumerate([0, 0, 0, 1, 1]))),
            dict(n=5, kept=1, lost=2, gained=1, changed=3, failed=1),
        )

    def test_verification_work(self):
        success = dict(
            row=dict(
                finish_ms=12100,
                verified=True,
                b=1000,
                base_ms=12000,
                ticks=350000,
                cap=20000000,
                handoff=dict(early=False),
            ),
            verification=dict(strict_violations=[dict(frame=10700)], verification_replay_ticks=36200, verifier_calls=1),
            acquisition_verification_replay_ticks=12100,
            acquisition_verifier_calls=1,
        )
        d = report.work([success])
        self.assertEqual((d["charged"], d["verifier_calls"], d["late_finishes"]), (398300, 2, 1))
        success["acquisition_verification_replay_ticks"] = 0
        with self.assertRaises(ValueError):
            report.work([success])


if __name__ == "__main__":
    unittest.main()
