"""Synthetic paired outcomes and public recalculation of stock-replay accounting."""

import json
import tempfile
import unittest
from itertools import product
from pathlib import Path

from tools import acg_pair_outcomes as comparisons
from tools import acg_stock_replays as replay
from tools.acg_report_io import sha


class PairingTests(unittest.TestCase):
    def test_all_possible_completion_patterns(self):
        for x, y, z, w in product([0, 1], repeat=4):
            r = comparisons.describe([(x, y, z, w)])
            self.assertEqual(50 * (x + y - z - w), r["difference_pp"])
            self.assertEqual(r["same_receiver"]["both"], x * z + y * w)
            self.assertEqual(r["same_window"]["both"], x * w + y * z)
            self.assertEqual(sum(r["patterns"].values()), 1)
            self.assertEqual(r["patterns"][f"{x}{y}{z}{w}"], 1)

    def test_fixed_prefix_and_fixed_tape_disagreement(self):
        stats = comparisons.describe([(1, 0, 1, 0)])
        self.assertEqual(stats["difference_pp"], 0)
        self.assertEqual(stats["same_window"]["first_only"], 1)
        self.assertEqual(stats["same_receiver"]["first_only"], 0)
        with self.assertRaises(ValueError):
            comparisons.describe([(1, 1, 0, 2)])

    def test_no_effect_when_identical_inputs(self):
        all_same = {h: ((1, 0, 1, 0), True) for h in comparisons.DURATIONS}
        self.assertEqual(comparisons.group([all_same])["change_3_to_8"]["tied"], 1)
        with self.assertRaises(ValueError):
            comparisons.group([all_same | {1000: ((1, 0, 0, 1), True)}])


class StockAccountingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.roots = (Path(self.tmp.name) / "private", Path(self.tmp.name) / "reduced")

    def tearDown(self):
        self.tmp.cleanup()

    def make_panel(self, items):
        raw, out = (d / "short-panel" for d in self.roots)
        for d in (raw, out):
            d.mkdir(parents=True)
        (raw / "manifest.json").write_text("{}")
        seal = sha(raw / "manifest.json")
        old, new = [], []
        for i, (finish, h, s) in enumerate(items):
            base = {
                "track": "desert-1",
                "finish_ms": finish,
                "input_sha256": h,
                "verified": bool(finish),
                "terminal": "finish" if finish else "limit",
            }
            row = base | {"recording": s} if s else base
            p = raw / f"job-{i:04d}.json"
            p.write_text(json.dumps(dict(job=[i], manifest_sha256=seal, data=dict(row=row))))
            old.append(dict(job=[i], private_sha256=sha(p), status="completed"))
            new.append(dict(job=[i], status="completed", row=base, verification=dict(fresh_process_verified=True)))
        output = out / "results.json"
        output.write_text(json.dumps(dict(study="short-panel", completed=True, jobs=new, manifest_sha256=seal)))
        (raw / "dispatch.json").write_text(
            json.dumps(dict(completed=True, jobs=old, result_sha256=sha(output), manifest_sha256=seal))
        )

    def test_multiple_encodings_and_partial_batch(self):
        self.make_panel(
            [(i + 10, f"{i:064x}", "synthetic") for i in range(9)]
            + [(10, "0" * 64, "second"), (10, "0" * 64, "synthetic"), (None, None, None)]
        )
        public = replay.inventory("short", False, self.roots)
        private = replay.inventory("short", True, self.roots)
        self.assertEqual(public[0], private[0])
        self.assertEqual(public[3], private[3])
        self.assertEqual(len(private[2]["desert-1", 10, "0" * 64]), 2)
        self.assertEqual(len(private[0]["desert-1", 0]), 8)
        self.assertEqual(len(private[0]["desert-1", 1]), 1)
        self.assertEqual(private[3]["identities"], 9)
        self.assertEqual(private[3]["successes"], 11)
        (self.roots[0] / "short-panel/job-0000.json").write_text("{}")
        with self.assertRaises(ValueError):
            replay.inventory("short", True, self.roots)

    def test_empty_success_set(self):
        self.make_panel([(None, None, None)])
        batches, counts, _, params, _ = replay.inventory("short", True, self.roots)
        (key,) = batches
        self.assertEqual(params["identities"], 0)
        self.assertEqual(key, ("empty", 0))
        reply = dict(gjs=None, verdicts=[], requests=0, worker_ms=0)
        replay.check_response(key, [], reply, counts)
        with self.assertRaises(ValueError):
            replay.check_response(key, [], reply | dict(requests=3), counts)

    def test_response_and_offsets(self):
        key = ("summer-2", 12000, "1" * 64)

        def verify(entries):
            reply = dict(gjs=18002, worker_ms=5, requests=3 * len(entries), verdicts=entries)
            replay.check_response(("summer-2", 0), [key], reply, {key: 1})

        verdict = dict(frame=12000, input_sha256=key[2], variant=0, answers=[True, False, False])
        verify([verdict])
        for invalid in (
            [],
            [verdict, verdict],
            [verdict | dict(frame=12001)],
            [verdict | dict(variant=1)],
            [verdict | dict(answers=[True, False, True])],
            [verdict | dict(answers=[1, False, False])],
        ):
            with self.assertRaises(ValueError):
                verify(invalid)


if __name__ == "__main__":
    unittest.main()
