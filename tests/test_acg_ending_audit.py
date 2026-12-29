"""Synthetic ending-rule checks and two sealed source-only audit regressions."""

import math
import sys
import unittest
from itertools import product
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_ending_audit as a


class EndingRules(unittest.TestCase):
    def test_lower_borrower_score_means_opposite_donor(self):
        for saved, fast in [((10, 11), "A"), ((11, 10), "B"), ((10, 10), "A")]:
            self.assertEqual(a.decisions(saved, (100.1, 100.1)), (fast, fast))
            self.assertEqual(a.decisions(saved, (100, math.nextafter(100, 101))), (fast, "B"))
            self.assertEqual(a.decisions(saved, (3, 2)), (fast, "A"))
        for scores in ((math.nan, 1), (1, math.inf), (1,)):
            with self.assertRaises(ValueError):
                a.decisions((1, 2), scores)

    def test_starting_geometry_only(self):
        score = dict(lag=1, distance_m=0.5, signed_deficit_mps=-1, heading_deg=3, value=66)
        row = dict(
            b=1000,
            order="OB",
            actual_borrowed_ticks=4000,
            guide="source",
            handoff={"frame": 9000},
            choice=dict(scores={"source": score, "standard": {"value": -100}, "once": {"value": 1}}),
        )
        self.assertEqual(a.handoff_score(row, "new"), 66)
        row.update(terminal="deadline", path=[], finish_ms=12)
        self.assertEqual(a.handoff_score(row, "new"), 66)
        for field, value in (
            ("order", "BO"),
            ("actual_borrowed_ticks", 3999),
            ("guide", "standard"),
            ("handoff", {"frame": 8999}),
        ):
            with self.assertRaises(ValueError):
                a.handoff_score({**row, field: value}, "new")
        score["value"] = 65
        with self.assertRaises(ValueError):
            a.handoff_score(row, "new")

    def test_two_receiver_encoding_and_all_256_binary_matrices(self):
        self.assertEqual([a.absolute("A", o) for o in a.ORDERS], ["AA", "AB", "BA", "BB"])
        self.assertEqual([a.absolute("B", o) for o in a.ORDERS], ["BB", "BA", "AB", "AA"])
        codes = ("AA", "AB", "BA", "BB")
        for cells in product((0, 1), repeat=8):
            matrix = {
                r: {c: (10 if cells[4 * i + j] else None, {}) for j, c in enumerate(codes)} for i, r in enumerate("AB")
            }
            for k in (0, 1):
                scores = [cells[i] + cells[4 + j] for i, j in product(range(4), repeat=2) if codes[i][k] == codes[j][k]]
                self.assertEqual(a.ceiling(matrix, k), max(scores))

    def test_trace_replay_and_trial_charges_stay_separate(self):
        meta = dict(cut=1000, starting=10000, saved=(9900, 9800))
        row = dict(
            b=1000,
            base_ms=10000,
            h=8000,
            prefix_ticks=9000,
            end_frame=9100,
            draws=1234,
            path=[dict(a=9000, index=3, steps=129 * 100 + 100, draws=2222)],
            terminal="finish",
            finish_ms=9100,
            ticks=10000 + 9000 + 13000,
        )
        old = a.costs(row, meta, "old")
        stats = a.summarize_branch((9100, old), 9900, 9000)
        self.assertEqual(stats["steps"], 32000)
        self.assertEqual(stats["replay"], 10000 + 3 * 9100)
        self.assertEqual(stats["probes"], 9000)
        self.assertEqual(stats["gain_ms"], 800)
        row.update(handoff={"frame": 9000}, reference_ticks=29700, limit_ms=10300, ticks=51700)
        new = a.costs(row, meta, "new")
        self.assertEqual(new["starting_trace"], 10000)
        self.assertEqual(new["solution_traces"], 19700)
        self.assertEqual(new["replay_T"], 10000)
        self.assertEqual(a.summarize_branch((9100, new), 9100)["tied"], 1)
        self.assertEqual(a.summarize_branch((9100, new), 9000)["slower"], 1)
        row.update(
            end_frame=9000,
            terminal="no_candidate",
            finish_ms=None,
            path=[dict(a=9000, index=-1, steps=129, draws=2222)],
            ticks=29700 + 9000 + 129,
        )
        failed = a.summarize_branch((None, a.costs(row, meta, "new")), 9900, 9000)
        self.assertEqual((failed["failed"], failed["replay"], failed["gain_ms"], failed["tied"]), (1, 0, 0, 0))
        with self.assertRaises(ValueError):
            a.costs({**row, "ticks": row["ticks"] + 1}, meta, "new")

    def test_only_two_real_decisions_when_the_openings_stay_own(self):
        c = dict(
            starting_trace=10000,
            solution_traces=0,
            played=9000,
            rollouts=12900,
            commits=100,
            replay_T=10000,
            replay_F=27300,
        )
        no = {**c, "replay_T": 0, "replay_F": 0}
        matrix = {"A": {"AA": (9100, c), "AB": (None, no)}, "B": {"BA": (9100, c), "BB": (None, no)}}
        choice = dict(fast="B", probe="A", borrow_A=20, borrow_B=10)
        x = a.per_pair(dict(starting=10000, saved=(9900, 9800), cut=1000), choice, matrix, "prefix")
        self.assertEqual((x["low"], x["high"], x["first"], x["last"]), (0, 2, 1, 2))
        self.assertEqual([x[k]["finishes"] for k in ("own", "fast_last", "probe_last")], [1, 0, 2])
        self.assertEqual([x[k]["probes"] for k in ("own", "fast_last", "probe_last")], [0, 0, 18000])
        self.assertEqual(x["probe_last"]["replay"], 2 * (10000 + 3 * 9100))

    def test_simulated_guide_equality_and_rejection_on_changed_hand_off(self):
        pair = ("mock", 1)
        case = (*pair, "standard", "OB")
        fields = (
            "prefix_sha256",
            "lock_sha256",
            "block_sha256",
            "stream",
            "draws",
            "handoff",
            "choice",
            "actual_borrowed_ticks",
            "actual_changed_ticks",
            "reference_ticks",
            "checkpoint_limits",
            "limit_ms",
            "terminal",
            "end_frame",
            "ticks",
            "finish_ms",
            "input_sha256",
            "verified",
        )
        src = dict(**dict.fromkeys(fields), guide_sha256="alpha", path=[{"index": 0}])
        anchors = {case: {"row": src}}
        selected = {pair: dict(digests=("alpha", "alpha", "beta"))}
        extra = {(*case, g): {"row": dict(src)} for g in a.NAMES}
        with patch.object(a, "ledger", return_value=extra):
            a.check_new_mixed(anchors, selected, "standard")
            extra[*case, "standard"]["row"]["ticks"] = 100
            with self.assertRaises(ValueError):
                a.check_new_mixed(anchors, selected, "standard")
            extra[*case, "once"]["row"].update(ticks=111, path=[{"index": 4}])
            a.check_new_mixed(anchors, selected, "once")
            extra[*case, "once"]["row"]["handoff"] = {"frame": 7}
            with self.assertRaises(ValueError):
                a.check_new_mixed(anchors, selected, "once")


class CompleteSourceLedgers(unittest.TestCase):
    def test_reconstruct_without_reading_solution_guidance(self):
        real = a.read

        def closed(name):
            if "mixed-guides" in name:
                self.fail("source audit opened an unrelated guide ledger")
            return real(name)

        with patch.object(a, "read", side_effect=closed):
            for panel, n, results, units in (
                ("old", 122, (220, 202, 207, 167, 229, 151, 230), 2202000),
                ("new", 54, (103, 76, 83, 67, 88, 69, 91), 1038000),
            ):
                result = a.verify(panel, "source")
                t = result["totals"]
                self.assertEqual(len(result["pairs"]), n)
                self.assertEqual(
                    tuple(t[k]["finishes"] for k in ("own", "fast_last", "probe_last"))
                    + tuple(t[k] for k in ("low", "high", "first", "last")),
                    results,
                )
                self.assertEqual(t["probe_last"]["probes"], units)
                self.assertEqual(t["score_ties"], 0)
                for k in a.POLICIES:
                    x = t[k]
                    self.assertEqual(2 * n, x["failed"] + x["finishes"])
                    self.assertEqual(x["finishes"], x["better"] + x["tied"] + x["slower"])
            self.assertEqual(result["distinct"]["n"], 44)
            with self.assertRaises(ValueError):
                a.verify("old", "once")


if __name__ == "__main__":
    unittest.main()
