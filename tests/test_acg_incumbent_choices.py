"""Verify the offline decision made before observing candidate outcomes."""

import sys
import unittest
from itertools import product
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_incumbent_choices as policy


class ProbeChoices(unittest.TestCase):
    def test_ties_failures_and_tiny_changes(self):
        self.assertEqual(policy.choose(35, 35, 35)["both"], "now")
        self.assertEqual(policy.choose(35, 34, 34)["both"], "own")
        self.assertEqual(policy.choose(35, 34, 33.99999999), {"solo": "own", "both": "exchange"})
        self.assertEqual(policy.choose(35, None, 34), {"solo": "now", "both": "exchange"})
        self.assertEqual(policy.choose(35, None, None)["both"], "now")
        with self.assertRaises(ValueError):
            policy.choose(35, float("nan"), None)

    def test_terminals(self):
        row = dict(b=1000, h=3000, handoff=dict(early=True, finished_during_playback=False, frame=3980), choice=None)
        self.assertIsNone(policy.estimate(row))
        row["handoff"].update(early=False, finished_during_playback=True)
        self.assertEqual(policy.estimate(row), 3980)
        row["handoff"].update(finished_during_playback=False)
        with self.assertRaises(ValueError):
            policy.estimate(row)

    def test_qualifiers_use_only_given_inputs(self):
        phases = {k: {} for k in ("generation", "qualification", "prediction")}
        for track, rep in product(range(9), range(8)):
            t = f"T{track}"
            q = {"eligible": not (track or rep)}
            phases["qualification"][t, rep] = dict(qualification=q)
            for arm in policy.ARMS:
                phases["generation"][t, rep, arm] = dict(row={"finish_ms": 19100, "verified": True})
        cut = {k: dict(prefix_sha256=k, matches_source=k == "standard") for k in policy.ARMS}
        phases["qualification"]["T0", 0]["qualification"].update(
            b=1000, base_ms=19000, geometry=dict(cut=cut, source_prefix_sha256="standard")
        )
        for a, h, m in product(policy.ARMS, policy.DURATIONS, policy.MODES):
            choice = {"scores": {"source": {"value": 60 if m == "own" else 14}}}
            hand = {"early": False, "finished_during_playback": False, "frame": 1000 + h}
            synthetic = dict(
                track="T0",
                replicate=0,
                receiver=a,
                b=1000,
                h=h,
                mode=m,
                handoff=hand,
                base_ms=19000,
                choice=choice,
                prefix_sha256=a,
            )
            phases["prediction"]["T0", 0, a, m, h] = dict(row=synthetic)
        actual_sha = policy.sha

        def digest(path):
            if path.name != "results.json":
                return actual_sha(path)
            return "d" * 64

        with (
            patch.object(policy, "ledger", side_effect=lambda k: phases[k]),
            patch.object(policy, "sha", side_effect=digest),
        ):
            choices = policy.calculate()["rows"]
        self.assertEqual([x["both"] for x in choices], ["now", "now", "exchange", "exchange"])
        self.assertEqual([x["solo"] for x in choices], ["now", "now", "own", "own"])
        self.assertEqual(choices[3]["remaining_ms"], 18100)


if __name__ == "__main__":
    unittest.main()
