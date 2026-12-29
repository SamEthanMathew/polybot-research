"""Artificial stream ledgers built in memory from the closed round-zero records.

The fixture reuses existing outcomes under invented replays. It tests numerical
consistency and never reads the new acquisition, writes a file or runs a game.
"""

import hashlib
import sys
import unittest
from copy import deepcopy
from itertools import product
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_streams_audit as audit


def fixture(ref):
    prior = audit.original._read(audit.DIRECTORY / "play/results.json")
    old = {tuple(e["job"]): e for e in prior["jobs"]}
    order = ("OO", "OB", "BO", "BB")
    stream = {(r["track"], r["replicate"], r["round"]): r["stream"] for r in ref.parameters["streams"]}
    pairs = sorted({k[:2] for k in old}, key=lambda p: (-old[*p, "standard", "OO"]["row"]["base_ms"], p))
    jobs = []
    for p, k, arm, position in product(pairs, range(1, 4), ("standard", "once"), order):
        e = deepcopy(old[*p, arm, position])
        e["job"].append(k)
        row = e["row"]
        row["stream"] = stream[*p, k]
        offsets = ref.draws[*p, k]
        row["draws"] = offsets[row["b"] // 1000 + 8]
        for d in row["path"]:
            d["draws"] = offsets[d["a"] // 1000 + 1]
        jobs.append(e)
    return dict(
        completed=True,
        study="fast/streams",
        manifest_sha256=hashlib.sha256(b"mock").hexdigest(),
        jobs=jobs,
        parameters=deepcopy(ref.parameters),
    )


class Streams(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = audit.reference()
        cls.doc = fixture(cls.ref)
        cls.index = {tuple(e["job"]): i for i, e in enumerate(cls.doc["jobs"])}

    def changed(self, key):
        i = self.index[key]
        jobs = self.doc["jobs"].copy()
        jobs[i] = deepcopy(jobs[i])
        return dict(self.doc, jobs=jobs), jobs[i]

    def test_verify_interface_on_synthetic_ledger(self):
        with (
            patch.object(audit.original, "_read", return_value=self.doc) as public,
            patch.object(audit, "reference", return_value=self.ref),
        ):
            result = audit.verify()
            public.assert_called_once_with(audit.DIRECTORY / "streams/results.json")
        self.assertEqual(result["guard"]["minimum"], 103749)
        self.assertEqual(len(self.index), 1656)
        total = result["total"]
        self.assertEqual(total["reserve"], 12_364_247_928)
        self.assertEqual(total["charged"], 3 * (1_233_750_605 + 12_845_367 + 937_563_350 + 5_571_658))
        identities = {
            (r["track"], r["finish_ms"], r["input_sha256"]) for r in self.ref.cells.values() if r["finish_ms"]
        }
        self.assertEqual(total["distinct"], len(identities))
        for k in range(1, 4):
            r = result["rounds"][k]
            self.assertEqual(
                (r["jobs"], r["finishes"], r["early"], r["limit"], r["no_candidate"]), (552, 179, 34, 66, 273)
            )
            self.assertEqual(r["verifier_calls"], 358)
            self.assertEqual(r["late_crossings"], 0)
            self.assertEqual(r["replay"], 18_417_025)
            self.assertEqual(r["ticks"], r["references"] + r["playback"] + r["commits"] + r["rollouts"])
            self.assertLess(r["max_draws"], 100000)
            self.assertEqual([v["finishes"] for v in r["by_order"].values()], [122, 44, 5, 8])
            self.assertEqual(set(v["jobs"] for v in r["by_order"].values()), {138})

    def test_guard_first_admissible_and_boundary(self):
        seed = 883_200_000
        previous = [(seed + i + n * 0x6D2B79F5) % 2**32 for i, n in enumerate((0, -99999, 99999, 100000))]
        labels, minimum = audit.labels(previous, [("test", 0)])
        self.assertEqual((labels[0]["stream"], minimum), (seed + 3, 100000))
        with self.assertRaisesRegex(ValueError, "no permitted label"):
            audit.labels(range(seed, seed + 1000), [("test", 0)])

    def test_prior_and_schedule(self):
        self.assertEqual(len(self.ref.parameters["prior_labels"]), 2556)
        self.assertEqual(len(self.ref.parameters["streams"]), 207)
        self.assertEqual(max(map(audit.budget, self.ref.cells.values())), 20_716_753)
        jobs = self.doc["jobs"]
        for doc in (
            dict(self.doc, completed=False),
            dict(self.doc, completed=1),
            dict(self.doc, jobs=jobs[1:]),
            dict(self.doc, jobs=[jobs[1], jobs[0], *jobs[2:]]),
            dict(self.doc, jobs=[jobs[1], *jobs[1:]]),
        ):
            with self.assertRaises(ValueError):
                audit.audit(doc, self.ref)
        for k in ("prior_labels", "streams", "parent_sha256", "decisions_sha256", "generation_sha256", "total_reserve"):
            params = deepcopy(self.doc["parameters"])
            if k == "prior_labels":
                params[k].pop()
            elif k == "streams":
                params[k][0]["stream"] += 1
            else:
                params[k] = 0
            with self.subTest(field=k), self.assertRaises(ValueError):
                audit.audit(dict(self.doc, parameters=params), self.ref)

    def test_exact_pre_search_fields(self):
        for name in ("handoff", "raw", "choice", "guide", "block", "spent", "unknown", "stream"):
            doc, e = self.changed(self.ref.schedule[0])
            r = e["row"]
            if name == "handoff":
                r["handoff"]["frame"] -= 1
            elif name == "raw":
                r["handoff"]["state_sha256"] = "f" * 64
            elif name == "choice":
                r["choice"]["scores"]["source"]["distance_m"] += 0.1
            elif name == "guide":
                r["guide"] = "once"
            elif name == "block":
                r["block_sha256"][0] = "e" * 64
            elif name == "spent":
                r["actual_borrowed_ticks"] = False
            elif name == "unknown":
                r["unexpected"] = None
            else:
                r["stream"] = self.ref.cells[self.ref.schedule[0][:4]]["stream"]
            with self.subTest(name=name), self.assertRaises(ValueError):
                audit.audit(doc, self.ref)

    def test_early_skip_and_endpoints(self):
        for terminal in ("deadline", "no_candidate", "finish", "limit"):
            key = next(k for k in self.ref.schedule if self.ref.cells[k[:4]]["terminal"] == terminal)
            doc, e = self.changed(key)
            row = e["row"]
            row["draws"] -= 1
            with self.subTest(terminal=terminal), self.assertRaisesRegex(ValueError, "draws"):
                audit.audit(doc, self.ref)
            row["draws"] += 1
            row["end_frame"] -= 1
            with self.subTest(terminal=terminal), self.assertRaises(ValueError):
                audit.audit(doc, self.ref)

    def test_path_and_check_costs(self):
        key = next(k for k in self.ref.schedule if self.ref.cells[k[:4]]["terminal"] == "finish")
        for name in ("a", "index", "steps", "draws", "ticks", "replay", "fresh", "calls", "work", "bad_type"):
            doc, e = self.changed(key)
            r = e["row"]
            if name in ("a", "steps", "draws"):
                r["path"][0][name] = 0
            elif name == "index":
                r["path"][0]["index"] = -1
            elif name == "ticks":
                r["ticks"] += 1
            elif name == "replay":
                e["acquisition_verification_replay_ticks"] -= 1
            elif name == "fresh":
                e["verification"]["verification_replay_ticks"] -= 1
            elif name == "calls":
                e["acquisition_verifier_calls"] = True
            elif name == "work":
                r["path"][-1]["steps"] += 1000000
                r["ticks"] += 1000000
            else:
                r["path"] = None
            with self.subTest(field=name), self.assertRaises(ValueError):
                audit.audit(doc, self.ref)

    def test_reported_process_times(self):
        key = next(k for k in self.ref.schedule if self.ref.cells[k[:4]]["terminal"] == "finish")
        for name, maximum in (("row", 5_400_000), ("verification", 300_000)):
            doc, e = self.changed(key)
            e[name]["wall_ms"] = maximum + 1
            with self.subTest(section=name), self.assertRaisesRegex(ValueError, "time limit"):
                audit.audit(doc, self.ref)

    def test_new_outcomes_are_allowed(self):
        doc, e = self.changed(("desert-1", 0, "standard", "OO", 1))
        row = e["row"]
        self.assertTrue(row["verified"])
        start = row["b"] + 8000
        # Artificial first-pool miss at the first prohibited tick.
        step = row["path"][0]
        step.update(index=-1, steps=129 * (row["checkpoint_limits"][0] + 1 - start))
        row.update(
            terminal="no_candidate",
            path=[step],
            end_frame=start,
            finish_ms=None,
            input_sha256=None,
            verified=None,
            ticks=row["reference_ticks"] + start + step["steps"],
        )
        e.update(verification=None, acquisition_verifier_calls=0, acquisition_verification_replay_ticks=0)
        result = audit.audit(doc, self.ref)
        self.assertEqual([result["rounds"][i]["finishes"] for i in (1, 2, 3)], [178, 179, 179])
        e["verification"] = {}
        with self.assertRaisesRegex(ValueError, "verification on failure"):
            audit.audit(doc, self.ref)

    def test_strict_issue_count_and_repeated_digest(self):
        doc, e = self.changed(("desert-1", 0, "standard", "OO", 1))
        r, v = e["row"], e["verification"]
        late = v["reference_crossings"][0] + 2001
        v["candidate_crossings"][0] = late
        with self.assertRaisesRegex(ValueError, "strict_violations"):
            audit.audit(doc, self.ref)
        v["strict_violations"] = [dict(checkpoint=0, frame=late, limit=late - 1)]
        with self.assertRaisesRegex(ValueError, "encoding"):
            audit.audit(doc, self.ref)
        r["input_sha256"] = hashlib.sha256(b"mock new finish").hexdigest()
        result = audit.audit(doc, self.ref)
        self.assertEqual(result["total"]["late_crossings"], 1)
        self.assertEqual(result["rounds"][1]["late_finishes"], 1)
        self.assertEqual(result["rounds"][2]["late_finishes"], 0)


if __name__ == "__main__":
    unittest.main()
