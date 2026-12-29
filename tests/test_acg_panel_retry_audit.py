"""Test independent retry accounting without reading any new-panel results."""

import sys
import unittest
from itertools import product
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_panel_retry_audit as audit

A = ("demo", 2, "standard")
B = ("demo", 2, "once")
C = ("other", 1, "standard")
NOMINAL = (1, 2, 3)
EMPTY = audit.Attempt(1, 0, None, False, False)
MOVED = audit.Attempt(1, 0, None, True, False)
EARLY = audit.Attempt(1, 0, None, False, True)
WIN = audit.Attempt(6, 3, 10001, True, False)


def sample(key=A, stream=0, mode="exchange", h=8000, guide="source"):
    """Synthetic verified result with a partial final commitment and three traces."""
    row = dict(
        track=key[0],
        replicate=key[1],
        receiver=key[2],
        b=1000,
        base_ms=10000,
        limit_ms=10300,
        mode=mode,
        h=h,
        guide=guide,
        guide_ms=10000,
        reference_ticks=30000,
        handoff=dict(frame=9000, early=False, finished_during_playback=False),
        prefix_sha256="prefix",
        lock_sha256="lock",
        guide_sha256="guide",
        path=[dict(a=9000, index=0, steps=129500)],
        ticks=168500,
        terminal="finish",
        end_frame=9500,
        finish_ms=9500,
        verified=True,
    )
    if stream:
        row["round_no"] = stream
    job = [*key, stream] if stream else [*key, mode, h, guide]
    return dict(
        job=job,
        row=row,
        status="completed",
        acquisition_verifier_calls=1,
        acquisition_verification_replay_ticks=9500,
        verification=dict(fresh_process_verified=True, verifier_calls=1, verification_replay_ticks=29000),
    )


class IndependentCharges(unittest.TestCase):
    def test_reserve_clipped_at_every_layer(self):
        for remaining in (1, 999, 1000, 1001, 2500, 3999, 4000, 4099, 25000):
            limit = 9000 + remaining
            base = limit - 300
            refs = base + 2 * limit
            expected = refs + 9000 + base + 3 * limit
            for d in range(9000, limit, 1000):
                expected += 129 * min(limit - d, 4000) + min(limit - d, 1000)
            self.assertEqual(audit.reserve(base, 1000, refs), expected)

    def test_cost_and_proof(self):
        item = sample()
        self.assertEqual(audit.inspect(item, True), audit.Attempt(168500, 38500, 9500, True, False))
        for field, value in (("ticks", 168499), ("end_frame", 9600), ("verified", False)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit.inspect(dict(item, row=dict(item["row"], **{field: value})), True)
        item["verification"]["verification_replay_ticks"] -= 1
        with self.assertRaisesRegex(ValueError, "replay charge"):
            audit.inspect(item, True)

    def test_empty_pool_and_playback_are_distinct(self):
        item = sample()
        item.update(verification=None, acquisition_verifier_calls=0, acquisition_verification_replay_ticks=0)
        row = item["row"]
        row.update(terminal="no_candidate", end_frame=9000, finish_ms=None, verified=None)
        with self.assertRaisesRegex(ValueError, "winner"):
            audit.inspect(item, True)
        row["path"][0]["index"] = -1
        self.assertEqual(audit.inspect(item, True), audit.Attempt(168500, 0, None, False, False))
        row["handoff"].update(early=True, frame=8100)
        row.update(terminal="deadline", path=[], end_frame=8100, ticks=38100)
        self.assertEqual(audit.inspect(item, True), audit.Attempt(38100, 0, None, False, True))

    def test_join_complete_shuffled_panel(self):
        cells = product((B, A), ("own", "exchange"), (3000, 8000), ("standard", "source", "once"))
        first = dict(study="layouts/recovery", completed=True, jobs=[sample(k, 0, m, h, g) for k, m, h, g in cells])
        fresh = dict(study="layouts/retries", completed=True, jobs=[sample(k, s) for s in (3, 1, 2) for k in (A, B)])
        amount = audit.reserve(10000, 1000, 30000)
        with patch.dict(audit.PAIRS, new={"demo": 1}), patch.dict(audit.RESERVE_TOTALS, new=2 * amount):
            reserves, entries = audit.index("new", first, fresh)
            self.assertEqual(reserves, {A: amount, B: amount})
            self.assertEqual(entries[B, 0]["job"], [*B, "exchange", 8000, "source"])
            self.assertEqual(entries[A, 1], fresh["jobs"][2])
            with self.assertRaisesRegex(ValueError, "incomplete phase"):
                audit.index("new", first, dict(fresh, completed=False))
            fresh["jobs"][0]["row"]["reference_ticks"] += 1
            with self.assertRaisesRegex(ValueError, "cost basis"):
                audit.index("new", first, fresh)
            fresh["jobs"][0] = fresh["jobs"][1]
            with self.assertRaisesRegex(ValueError, "duplicate"):
                audit.index("new", first, fresh)


class IndependentAdmission(unittest.TestCase):
    def test_filter_can_exchange_one_winner_for_another(self):
        # With 18 steps left, only one 10-step reserve can fund a 9-step win.
        def fetch(key, stream):
            return WIN if stream else EMPTY if key == A else MOVED

        reserves = {B: 10, A: 10}
        default = audit.allocate(reserves, fetch, NOMINAL, False)
        filtered = audit.allocate(reserves, fetch, NOMINAL, True)
        self.assertEqual(default["routes"], {A: (0, 1), B: (0,)})
        self.assertEqual(filtered["routes"], {A: (0,), B: (0, 1)})
        self.assertEqual(default["finish_ms"], {A: 10001})
        self.assertEqual(filtered["finish_ms"], {B: 10001})
        self.assertEqual(default["spent"], filtered["spent"])

    def test_initial_filter_only_and_first_verified_finish(self):
        permitted = {(A, 0): MOVED, (B, 0): EARLY, (A, 3): EMPTY, (A, 2): WIN}
        report = audit.allocate({B: 10, A: 10}, lambda k, i: permitted[k, i], (3, 2, 1), True)
        self.assertEqual(report["routes"], {A: (0, 3, 2), B: (0,)})
        self.assertEqual(report["spent"], 12)
        self.assertEqual(report["replay"], 3)

    def test_skip_expensive_admit_exact_reserve_no_cross_layout_credit(self):
        # The first layout has 10 left after its two initial attempts, the second has 19.
        permitted = {(A, 0): audit.Attempt(14, 0, None, True, False), (B, 0): MOVED, (B, 1): WIN, (C, 0): MOVED}
        report = audit.allocate({A: 15, B: 10, C: 20}, lambda k, i: permitted[k, i], NOMINAL, False)
        self.assertEqual(report["routes"], {A: (0,), B: (0, 1), C: (0,)})
        self.assertEqual(report["unused"], 20)
        self.assertEqual([r["visits"] for r in report["rounds"]], [3, 3, 2, 2])

    def test_bad_order_and_excess_cost(self):
        with self.assertRaises(ValueError):
            audit.allocate({A: 10}, None, (1, 1, 2), True)
        with self.assertRaisesRegex(ValueError, "reserve"):
            audit.allocate({A: 8}, lambda *_: WIN, NOMINAL, False)

    def test_complete_historical_panel(self):
        result = audit.verify("old")
        self.assertEqual(result["collection"]["spent"], 2_710_596_388)
        target = {"123": 29, "132": 29, "213": 29, "231": 27, "312": 28, "321": 29}
        self.assertEqual(result["orders"].keys(), target.keys())
        for code, policies in result["orders"].items():
            self.assertEqual(policies["default"]["finishes"], target[code])
            self.assertEqual(policies["default"]["finish_ms"], policies["filtered"]["finish_ms"])
        main = result["orders"]["123"]
        for name, passes, spent in (("default", 816, 1_644_939_021), ("filtered", 418, 1_505_047_322)):
            policy = main[name]
            self.assertEqual((policy["passes"], policy["spent"]), (passes, spent))
            self.assertEqual(sum(result["charges"][k][s] for k, path in policy["routes"].items() for s in path), spent)


if __name__ == "__main__":
    unittest.main()
