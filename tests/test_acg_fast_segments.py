"""Closure of the prospective assignment set and synthetic integrity checks."""

import sys
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import acg_fast_segments as fresh
from test_acg_segments import JOB, PAIR, case


def example():
    data, (arms, streams, selected, probes, source) = case()
    row = data["row"]
    row["cap"] = fresh.gen.CAP
    row["stream"] = streams[PAIR]["recovery"] = 883_000_000
    row["draws"] = fresh.gen.draws(row["stream"], row["limit_ms"])[9]
    source[*PAIR, "standard", "AAAA"].update({k: deepcopy(row[k]) for k in fresh.META})
    return data, (SimpleNamespace(arms=arms, selected=selected, streams=streams), source, probes)


class FreshFour(unittest.TestCase):
    def test_public_schedule(self):
        path = fresh.x.OUT / "fast/play/results.json"
        self.assertEqual(fresh.x.sha(path), fresh.PARENT)
        self.assertEqual(fresh.x.sha(fresh.PLAN), fresh.PLAN_SHA)
        rows, probes = fresh.anchors(fresh.x.read(path)["jobs"])
        self.assertEqual((len(rows), len(probes)), (552, 276))
        selected = {j[:2]: r for j, r in rows.items()}
        jobs = fresh.schedule(selected)
        self.assertTrue(rows.keys().isdisjoint(jobs))
        self.assertEqual({w for *_, w in [*rows, *jobs]}, set(fresh.blocks.ALL))
        for p in selected:
            for w in fresh.blocks.ANCHORS:
                a = rows[*p, "standard", w]
                b = rows[*p, "once", w]
                self.assertEqual(a["lock_sha256"], b["lock_sha256"])
                self.assertNotEqual(a["prefix_sha256"], b["prefix_sha256"])
        with self.assertRaises(AssertionError):
            fresh.schedule(dict(list(selected.items())[1:]))

    def test_single_early_trial(self):
        data, args = example()
        result = fresh.check(JOB, data, *args)
        self.assertEqual(result["row"], data["row"])
        self.assertEqual(result["acquisition_verifier_calls"], 0)
        self.assertEqual(result["row"]["actual_borrowed_ticks"], 31)
        base, _, _ = args
        task = fresh.request(JOB, base.selected, base.streams, {})
        self.assertEqual(task["cap"], 27_000_000)
        self.assertEqual(task["order"], "AABA")
        self.assertEqual(task["stream"], 883_000_000)
        with self.assertRaises(AssertionError):
            fresh.request((*JOB[:3], "AABB"), base.selected, base.streams, {})

    def test_no_drift(self):
        data, args = example()
        for field, wrong in [
            ("h", 4000),
            ("cap", 20_000_000),
            ("draws", 0),
            ("stream", 870_000_000),
            ("b", 2000),
            ("reference_ticks", 30000),
            ("actual_changed_ticks", 1000),
            ("played_block_ticks", [0] * 4),
            ("ticks", 41032),
            ("block_donors", ["standard"] * 4),
            ("anchors_sha256", {}),
            ("terminal", "limit"),
            ("choice", {}),
            ("order", "AAAB"),
        ]:
            bad = deepcopy(data)
            bad["row"][field] = wrong
            with self.subTest(field=field), self.assertRaises(AssertionError):
                fresh.check(JOB, bad, *args)

    def test_filters_match_all_exposed_choices(self):
        for opening in "AB":
            x, y = ({w for w in fresh.blocks.ALL if w[i] == opening} for i in (0, 1))
            self.assertEqual([len(x), len(y), len(x & y)], [8, 8, 4])
            self.assertEqual(x.intersection(fresh.blocks.ANCHORS), y.intersection(fresh.blocks.ANCHORS))
            self.assertEqual(len(x.intersection(fresh.blocks.ANCHORS)), 2)
            self.assertTrue({s + f * 2 for s in ("AB", "BA") for f in "AB"} <= set(fresh.blocks.ORDERS))


if __name__ == "__main__":
    unittest.main()
