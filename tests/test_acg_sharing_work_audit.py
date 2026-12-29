"""Synthetic checks for the independent two-finish budget reconstruction."""

import sys
import unittest
from copy import deepcopy
from fractions import Fraction
from itertools import product
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_sharing_work_audit as audit


def synthetic_attempt():
    # The last 500-tick commitment reaches a finish. All 129 proposals ran for 800 ticks.
    meta = dict(base=9500, b=1000, saved=(9510, 9520), source="source", geometry={})
    trace = 9500 + 9510 + 9520
    steps = 129 * 800 + 500
    row = dict(
        base_ms=9500,
        b=1000,
        h=8000,
        guide="source",
        guide_ms=9500,
        guide_sha256="source",
        handoff=dict(early=False, finished_during_playback=False, frame=9000),
        reference_ticks=trace,
        limit_ms=9800,
        terminal="finish",
        end_frame=9500,
        finish_ms=9500,
        path=[dict(a=9000, index=97, steps=steps)],
        ticks=trace + 9000 + steps,
        verified=True,
        input_sha256="lap",
    )
    fresh = dict(fresh_process_verified=True, verifier_calls=1, verification_replay_ticks=3 * 9500)
    return dict(
        row=row, verification=fresh, acquisition_verifier_calls=1, acquisition_verification_replay_ticks=9500
    ), meta


class Work(unittest.TestCase):
    def test_absolute_orders_and_binary_patterns(self):
        for i, receiver in enumerate(("standard", "once")):
            letters = [audit.absolute(receiver, o) for o in ("OO", "OB", "BO", "BB")]
            self.assertEqual(letters, ["BB", "BA", "AB", "AA"] if i else ["AA", "AB", "BA", "BB"])
        for pattern in product((False, True), repeat=8):
            matrix = {r: {} for r in "AB"}
            for (r, c), win in zip(product("AB", audit.CODES), pattern, strict=True):
                matrix[r][c] = audit.Branch(win, 5 if win else 1)
            prices, best = audit.minima(matrix)
            left, right = ({c for c, v in matrix[k].items() if v.win} for k in "AB")
            feasible = dict(free=bool(left and right), both=bool(left & right))
            for key, j in (("first", 0), ("last", 1)):
                feasible[key] = bool({s[j] for s in left} & {s[j] for s in right})
            self.assertEqual(prices, {k: 10 if ok else None for k, ok in feasible.items()})
            self.assertEqual(best, {k: int(any(pattern)) + int(ok) for k, ok in feasible.items()})

    def test_unequal_successful_branches(self):
        matrix = {
            "A": {k: audit.Branch(True, v) for k, v in zip(audit.CODES, (2, 20, 6, 17), strict=True)},
            "B": {k: audit.Branch(True, v) for k, v in zip(audit.CODES, (15, 7, 10, 3), strict=True)},
        }
        prices, _ = audit.minima(matrix)
        self.assertEqual(prices, {"free": 5, "first": 9, "last": 12, "both": 16})
        self.assertEqual(audit.policy(matrix)["cost"], 5)
        self.assertEqual(audit.policy(matrix, "B", 100)["cost"], 123)

    def test_exact_caps_and_merged_negative_intervals(self):
        prices = [
            dict(free=2, first=3, last=4, both=6),
            dict(free=4, first=6, last=8, both=None),
            dict(free=12, first=21, last=24, both=None),
            dict(free=2, first=7, last=None, both=None),
            dict(free=None, first=None, last=None, both=None),
        ]
        curve = audit.profile(prices, ratio=True)
        self.assertEqual(curve["n"], 4)
        self.assertEqual(curve["span"], (-3, 0))
        self.assertEqual(curve["intervals"], [(Fraction(3, 2), 2), (Fraction(7, 2), None)])
        self.assertEqual([g for _, _, g in curve["points"]], [0, -2, -3, 0, 0, -1])
        self.assertEqual(audit.profile(prices)["intervals"], [(3, 4), (6, None)])
        empty = audit.profile(prices[-1:], ratio=True)
        self.assertEqual(empty, dict(n=0, span=(0, 0), intervals=[], points=[]))

    def test_charges_and_bad_records(self):
        entry, meta = synthetic_attempt()
        result = audit.charge(entry, meta)
        self.assertEqual(result.steps, sum(meta["saved"]) + 9500 + 9500 + 129 * 800)
        self.assertEqual(result.checks, 4 * 9500)
        for section, field in (
            ("row", "reference_ticks"),
            ("row", "ticks"),
            ("verification", "verification_replay_ticks"),
            (None, "acquisition_verification_replay_ticks"),
        ):
            bad = deepcopy(entry)
            obj = bad[section] if section else bad
            obj[field] -= 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit.charge(bad, meta)
        bad = deepcopy(entry)
        bad["row"]["path"][0]["steps"] += 1
        bad["row"]["ticks"] += 1
        with self.assertRaisesRegex(ValueError, "proposal work"):
            audit.charge(bad, meta)

    def test_same_budget_certificate_and_failed_own(self):
        rows = {}
        for i, first in enumerate((None, 11, 10)):
            rows["track", i] = dict(
                costs=dict(free=10, first=first, last=10, both=None),
                best=dict(free=2, first=1 + int(first is not None), last=2, both=1),
                own=dict(finishes=1, cost=9),
                fast=dict(finishes=2, cost=10),
                probe=dict(finishes=2, cost=11),
            )
        summary = audit.summarize(rows)
        self.assertEqual(summary["rules"]["fast"], dict(dual=3, impossible=1, dearer=1))
        self.assertEqual(summary["rules"]["probe"], dict(dual=3, impossible=1, dearer=0))
        self.assertEqual(summary["own"]["free"], 0)
        record, cases, caps = audit.output("Fastest", rows, summary)
        self.assertEqual(record["rules"]["fast"]["within"], 1)
        self.assertEqual(record["rules"]["probe"]["within"], 2)
        self.assertEqual([case["own_joint"] for case in cases], [0, 0, 0])
        self.assertEqual(caps[0]["end"], "10")
        self.assertIsNone(caps[-1]["end"])

    def test_unclosed_panel_rejected_before_loading_related_inputs(self):
        with patch.object(audit, "read", return_value={"study": "fast/play", "completed": False}) as source:
            with self.assertRaisesRegex(ValueError, "closed ledger"):
                audit.fastest()
            source.assert_called_once_with(audit.FOLLOW / "fast/play/results.json", None)

    def test_failed_cost_and_old_imputed_checks(self):
        entry, meta = synthetic_attempt()
        row = entry["row"]
        old = dict(meta, geometry=None)
        original = dict(row, prefix_ticks=9000, control=False, ticks=row["ticks"] - sum(meta["saved"]))
        charge = audit.charge({"row": original}, old, legacy=True)
        self.assertEqual(charge.checks, 4 * meta["base"])
        row["handoff"].update(early=True, frame=8990)
        row.update(
            finish_ms=None,
            end_frame=8990,
            ticks=row["reference_ticks"] + 8990,
            path=[],
            terminal="deadline",
            input_sha256=None,
            verified=None,
        )
        entry.update(acquisition_verifier_calls=0, acquisition_verification_replay_ticks=0, verification=None)
        self.assertEqual(audit.charge(entry, meta), audit.Branch(False, row["ticks"]))
        row["ticks"] += 10
        with self.assertRaisesRegex(ValueError, "search work"):
            audit.charge(entry, meta)

    def test_separate_probe_charges_and_ties(self):
        pair = ("winter-3", 1)
        entries, probes = {}, {}
        _, meta = synthetic_attempt()
        trace = meta["base"] + sum(meta["saved"])
        for r, frame in zip(audit.ARMS, [7000, 8999], strict=True):
            h = dict(finished_during_playback=False, early=True, frame=frame)
            row = dict(
                track=pair[0],
                replicate=1,
                receiver=r,
                order="OB",
                base_ms=9500,
                b=1000,
                reference_ticks=trace,
                handoff=h,
                choice=None,
                stream=23,
            )
            entries[*pair, r, "OB"] = dict(row=row)
            probes[*pair, r] = dict(row=dict(row, ticks=trace + frame))
        chosen = dict(pair=list(pair), fast="A", probe="A", tie=True)
        self.assertEqual(audit.choices(pair, meta, chosen, entries, probes), ("A", "A", 2 * trace + 15999))
        changed = probes[*pair, "standard"]["row"]["handoff"]
        changed.update(finished_during_playback=True, early=False)
        self.assertEqual(audit.choices(pair, meta, dict(chosen, probe="B", tie=False), entries, probes)[1], "B")
        bad = deepcopy(probes)
        bad[*pair, "once"]["row"]["ticks"] -= trace
        with self.assertRaisesRegex(ValueError, "probe trace"):
            audit.choices(pair, meta, chosen, entries, bad)
        with self.assertRaisesRegex(ValueError, "fixed donor"):
            audit.choices(pair, meta, chosen, entries, probes)


if __name__ == "__main__":
    unittest.main()
