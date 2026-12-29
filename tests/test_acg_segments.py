"""Constructed four-block cases and invariants without a game or recordings."""

import hashlib
import json
import sys
import unittest
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import acg_segments as s
from test_acg_blocks import PAIR, digest, fixture

JOB = (*PAIR, "standard", "AABA")


def case():
    data, args = fixture()
    r = data["row"]
    block = {w: [digest(w + str(i)) for i in range(4)] for w in s.predict.GUIDES}
    anchors = {k: digest("anchor" + k) for k in s.ANCHORS}
    anchors.update(AAAA=r["windows_sha256"]["standard"], BBBB=r["windows_sha256"]["once"])
    source = {(*PAIR, "standard", k): dict(lock_sha256=v) for k, v in anchors.items()}
    source[*PAIR, "standard", "AABB"].update(
        source_blocks_sha256=deepcopy(r["source_blocks_sha256"]), between_tape_changes=[30, 100]
    )
    donors = [s.SUPPLIERS[a] for a in JOB[-1]]
    r.update(
        order=JOB[-1],
        source_halves_sha256=r["source_blocks_sha256"],
        source_blocks_sha256=block,
        block_donors=donors,
        block_sha256=[block[w][i] for i, w in enumerate(donors)],
        anchors_sha256=anchors,
        between_tape_changes=[23, 7, 80, 20],
        played_block_ticks=[2000, 2000, 31, 0],
        planned_borrowed_ticks=2000,
        planned_changed_ticks=80,
    )
    return data, (*args, source)


class FourBlocks(unittest.TestCase):
    def test_coverage(self):
        self.assertEqual(len(s.ORDERS), 12)
        self.assertEqual(len(set(s.ALL)), 16)
        self.assertEqual(len(set(s.ALL) - set(s.ORDERS)), 4)
        self.assertEqual(set(s.ALL) - set(s.ORDERS), {"AAAA", "AABB", "BBAA", "BBBB"})
        self.assertEqual(tuple(sorted(s.ORDERS)), s.ORDERS)
        _, args = case()
        _, streams, pairs, _, _ = args
        jobs = s.schedule(pairs)
        self.assertEqual(jobs, [(*PAIR, a, o) for a in ("standard", "once") for o in s.ORDERS])
        records = {who: dict(row=dict(arm=who), forbidden="previous") for who in s.gen.ARMS}
        for job in jobs:
            task = s.payload(job, records, streams, pairs)
            self.assertEqual(set(task), {*s.KEYS, "stream", "cap", "b", "pair"})
            self.assertEqual(task["pair"]["once"], {"arm": "once"})
        with self.assertRaises(AssertionError):
            s.payload((*PAIR, "once", "BBAA"), records, streams, pairs)

    def test_closed_schedules(self):
        parent = s.parent_rows()
        pairs = {p[:2]: r for p, r in parent.items()}
        self.assertEqual(len(pairs), 54)
        jobs = s.schedule(pairs)
        self.assertEqual(len(jobs), 1296)
        self.assertEqual(
            hashlib.sha256((json.dumps(jobs, separators=(",", ":")) + "\n").encode()).hexdigest(), s.SCHEDULE_SHA
        )
        self.assertEqual(sum(s.bound(pairs[j[:2]]) for j in jobs), 9_815_965_872)
        for p in pairs:
            for k in s.ANCHORS:
                self.assertEqual(parent[*p, "standard", k]["lock_sha256"], parent[*p, "once", k]["lock_sha256"])

    def test_early_exit(self):
        data, args = case()
        reduced = s.validate(JOB, data, *args)
        self.assertEqual(reduced["row"]["handoff"]["frame"], 5031)
        self.assertIsNone(reduced["verification"])
        self.assertEqual(reduced["acquisition_verifier_calls"], 0)

    def test_malformed_assignments(self):
        data, args = case()
        for key, value in (
            ("ticks", 41032),
            ("actual_borrowed_ticks", 32),
            ("actual_changed_ticks", 32),
            ("planned_borrowed_ticks", 4000),
            ("planned_changed_ticks", 100),
            ("played_block_ticks", [2000, 2000, 30, 1]),
            ("order", "BBAB"),
            ("b", 2000),
            ("block_donors", ["once"] * 4),
            ("guide", "once"),
            ("draws", 0),
            ("between_tape_changes", [10, 20, 2001, 1]),
            ("prefix_sha256", digest("fake")),
            ("source_halves_sha256", {}),
            ("anchors_sha256", {}),
            ("block_sha256", [digest("f")] * 4),
            ("lock_sha256", data["row"]["anchors_sha256"]["AABB"]),
        ):
            bad = deepcopy(data)
            bad["row"][key] = value
            with self.subTest(key=key), self.assertRaises(AssertionError):
                s.validate(JOB, bad, *args)

    def test_must_recognise_an_identical_history(self):
        data, args = case()
        r = data["row"]
        r["actual_changed_ticks"] = 0
        with self.assertRaises(AssertionError):
            s.validate(JOB, data, *args)
        r["handoff"]["input_sha256"] = r["pure_history_sha256"]["standard"]
        s.validate(JOB, data, *args)


if __name__ == "__main__":
    unittest.main()
