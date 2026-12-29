"""Screen, integrity, and optional private integration controls on five earlier histories."""

from __future__ import annotations

import os
import sys
import unittest
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_finish_checks as checks
import acg_fixed_runs as fixed
import acg_layout_finish as worker


class Completion(unittest.TestCase):
    def test_gate(self):
        self.assertTrue(checks.policy_gate([200, 400], [200, 400]))
        self.assertFalse(checks.policy_gate([200, 401], [200, 400]))
        self.assertFalse(checks.policy_gate([201, 399], [200, 400]))
        self.assertFalse(checks.policy_gate([200], [200, 400]))

    def test_no_timeouts(self):
        self.assertEqual(checks.reduced(checks.EMPTY, None, {"empty": True}), {"row": {"empty": True}})
        with self.assertRaises(ValueError):
            checks.reduced(checks.EMPTY, None, {"empty": False})

    @unittest.skipUnless(os.environ.get("ACG_PRIVATE_CONTROLS") == "1", "requires private, previously studied inputs")
    def test_earlier_timeouts(self):
        base = fixed.OUT / "extension-tail"
        original = fixed.read(base / "reconstruct/results.json")["jobs"]
        order = {tuple(x["job"]): i for i, x in enumerate(original)}
        controls = {}
        for row in fixed.read(base / "extend/results.json")["jobs"]:
            a, s = row["aligned"], row["standard"]
            key = a["endpoint"]["finished"], s["endpoint"]["finished"], len(s["path"])
            controls.setdefault(key, row)
        self.assertEqual(len(controls), 5)
        for row in controls.values():
            i = order[tuple(row["job"])]
            cut = fixed.read(fixed.RAW / f"extension-tail/reconstruct/job-{i:04d}.json")["data"]
            sample = fixed.node(fixed.ROOT / "tests/acg_finish_fixture.mjs", cut)
            prior = sample["prior"]
            track, _, _, receiver, h, mode = row["job"]
            prior.update(receiver=receiver, replicate=i, mode=mode)
            job = track, i, receiver, mode, h, "source"
            actual = worker.execute(sample)
            public = checks.reduced(job, prior, actual)
            fixed.FixedStudy._validate_public(public)
            for k in ("aligned", "standard"):
                self.assertEqual(actual[k]["ticks"], row[k]["ticks"])
                self.assertEqual(actual[k]["endpoint"], row[k]["endpoint"])
            for k in ("gate", "ticks", "draws"):
                bad = deepcopy(public["row"])
                bad[k] = not bad[k] if k == "gate" else bad[k] + 1
                with self.assertRaises(ValueError):
                    checks.check(job, prior, bad)


if __name__ == "__main__":
    unittest.main()
