"""Tests for the conservative bound on the effect of an empty-pool exception."""

import sys
import unittest
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_guide_bounds as bounds
import acg_playback_transitions as original


def sample(d, extra=0):
    return dict(
        terminal="no_candidate",
        path=[dict(a=9000, index=-1, steps=129 * d + extra)],
        handoff=dict(frame=9000, checkpoint=1, early=False),
        limit_ms=20700,
        checkpoint_limits=[5050, 9000 + d - 1, 17500],
    )


class Opportunity(unittest.TestCase):
    def test_survival_certificate(self):
        self.assertTrue(bounds.initial_stop(sample(1)))
        self.assertTrue(bounds.initial_stop(sample(999)))
        self.assertFalse(bounds.initial_stop(sample(1000)))
        self.assertFalse(bounds.initial_stop(sample(999, 1)))
        with self.assertRaises(ValueError):
            bounds.initial_stop(sample(900, -1))
        with self.assertRaises(ValueError):
            bounds.initial_stop(sample(0))
        row = sample(624)
        row["limit_ms"] = 9624
        self.assertFalse(bounds.initial_stop(row))

    def test_assignment_signs_and_zero_tracks(self):
        keys = [("winter-2", 0, r) for r in ("once", "standard")]
        records = {
            (*k, m, h, g): dict(terminal="finish")
            for k, m, h, g in product(keys, ("own", "exchange"), (3000, 8000), bounds.GUIDES)
        }
        records[*keys[1], "exchange", 8000, "source"] = sample(624)
        records[*keys[0], "exchange", 8000, "source"] = sample(1450)
        records[*keys[0], "own", 3000, "source"] = sample(1450)
        records[*keys[1], "own", 3000, "source"] = dict(
            terminal="no_candidate", path=[dict(index=2), dict(index=-1, steps=420000)]
        )
        result, _ = bounds.calculate(records, keys)
        s = result["source"]
        self.assertEqual(s["all"]["survivor_min"], 1)
        self.assertEqual(s["all"]["initial_change_min"], 2)
        self.assertEqual(s["all"]["any_change_min"], 1)
        self.assertEqual(s["rates"]["survivor_min"], dict(pooled="1/2", equal_track="1/2", omit={}))
        self.assertEqual(s["by_track"]["winter-4"]["n"], 0)
        self.assertEqual(result["once"]["all"]["gap"], 0)

    def test_applied_to_historical_records(self):
        # Test the new calculation against all original stopped calls with known timings.
        keys, old, _, _ = original.paired_data()
        stops = original.index(original.read("stops.json")["rows"])
        jobs = {}
        for (k, h, m), r in old.items():
            event = stops.get((k, h, m))
            if event:
                initial = event["initial"]
                r.update(
                    handoff=dict(checkpoint=0, frame=initial["at"], early=initial["late"]),
                    checkpoint_limits=[initial["cutoff"]],
                    limit_ms=r["base_ms"] + 300,
                )
            jobs[*k, m, h, "source"] = r
        r = bounds.group(jobs, keys, "source")
        self.assertEqual([r[f] for f in bounds.METRICS], [197, 8, 48, 123, 23, -40])
        self.assertEqual(r["cells"]["8_exchange"]["within"], 40)
        self.assertEqual(sum(c["ambiguous"] for c in r["cells"].values()), 0)
        self.assertEqual(sum(c["beyond"] for c in r["cells"].values()), 241)


if __name__ == "__main__":
    unittest.main()
