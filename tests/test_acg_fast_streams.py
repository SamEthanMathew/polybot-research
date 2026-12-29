"""No repeated trial is launched here. Use the closed original grid and a test double."""

import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_fast_streams as study


class Streams(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = study.x.read(study.x.OUT / "fast/play/results.json")["jobs"]
        cls.cases = {tuple(e["job"][:2]): e["row"] for e in cls.old}

    def test_full_schedule(self):
        jobs = study.schedule(self.cases)
        self.assertEqual(len(set(jobs)), 3 * 552)
        self.assertEqual(jobs[0][0], "summer-5")
        for k in (1, 2, 3):
            self.assertEqual({j[:-1] for j in jobs if j[-1] == k}, {tuple(e["job"]) for e in self.old})

    def test_guard(self):
        prior = study.history()
        labels = study.spaced(prior, self.cases)
        data = json.dumps(labels, sort_keys=True, separators=(",", ":")) + "\n"
        self.assertEqual(hashlib.sha256(data.encode()).hexdigest(), study.LABEL_SHA)
        self.assertEqual(len(labels), 207)
        used = set(prior)
        for r in labels:
            n = r["stream"]
            for other in used:
                diff = ((n - other) * pow(0x6D2B79F5, -1, 2**32)) % 2**32
                self.assertGreaterEqual(min(diff, 2**32 - diff), 100_000)
            used.add(n)

    def test_reserve(self):
        rows = [e["row"] for e in self.old]
        amounts = [study.trial.suffices(r["base_ms"], r["b"] + 8000, r["reference_ticks"], True) for r in rows]
        self.assertEqual((max(amounts), 3 * sum(amounts)), (study.BOUND, study.RESERVE))

    def test_frozen_inputs(self):
        r = self.old[0]["row"]
        alt = copy.deepcopy(r)
        self.assertRaises(AssertionError, study.unchanged, alt, r)
        alt.update(stream=883_200_000, path=[], terminal="no_candidate", finish_ms=None, draws=123)
        study.unchanged(alt, r)
        for field in ("choice", "guide_sha256", "prefix_sha256", "checkpoint_limits", "block_donors"):
            self.assertRaises(AssertionError, study.unchanged, {**alt, field: "changed"}, r)
        alt["handoff"]["state_sha256"] = "0" * 64
        self.assertRaises(AssertionError, study.unchanged, alt, r)

    def test_probe_has_no_stream_dependent_measurement(self):
        p = ("summer-1", 0)
        j = (*p, "standard")
        source = study.trial.Stage(
            "play", None, {}, {}, {p: dict(recovery=1)}, {p: {}}, {j: dict(stream=1, ticks=222, choice=1)}
        )
        out = study.with_streams(source, [dict(track=p[0], replicate=p[1], round=2, stream=2)], 2)
        self.assertEqual(out.streams[p]["recovery"], 2)
        self.assertEqual(out.probes[j], dict(ticks=222, choice=1))
        self.assertEqual(source.probes[j]["stream"], 1)


if __name__ == "__main__":
    unittest.main()
