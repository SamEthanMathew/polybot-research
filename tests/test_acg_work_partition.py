"""Hand calculations for the exact call accounting, including early exits."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from acg_work_partition import aggregate, difference


def fake(decisions, end, terminal="limit", partial=False):
    rec = dict(
        track="fiction",
        seed=0,
        worker=0,
        receiver="a",
        mode="exchange",
        h=3000,
        b=1000,
        base_ms=5250,
        stream=7,
        prefix_sha256="p",
        lock_sha256="l",
        draws=77,
        terminal=terminal,
        end_frame=end,
        prefix_ticks=end if partial else 4000,
    )
    rec["path"] = [dict(a=4000 + 1000 * i, steps=t, index=k, draws=100 * (i + 1)) for i, (t, k) in enumerate(decisions)]
    rec["ticks"] = rec["prefix_ticks"] + 5250 + sum(t for t, k in decisions)
    return rec


class CostPartition(unittest.TestCase):
    def setUp(self):
        self.full = fake([(130000, 3), (71500, 4)], 5550)

    def test_actions_and_common_rollouts(self):
        # In both arms the second call includes 129 rollouts of 550 ticks and 550 played ticks.
        shorter = fake([(129000, 8), (71500, 4)], 5550)
        row = difference(shorter, self.full, 0)
        self.assertEqual(row["common_rollouts"], 1000)
        self.assertEqual(row["common_commits"], 0)
        self.assertEqual(row["different_slot"], 1)
        self.assertEqual(row["first_change_tick"], 4000)
        self.assertEqual(aggregate([row])["only_calls_share_pct"], 0)

    def test_empty_pool_still_counts(self):
        empty = fake([(12900, -1)], 4000, "no_candidate")
        r = difference(empty, self.full, 0)
        self.assertEqual(r["common_calls"], 1)
        self.assertEqual(r["finite_changes"], 0)
        self.assertEqual(r["opposed_empty"], 1)
        self.assertEqual(r["common_rollouts"], 129 * 900)
        self.assertEqual(r["common_commits"], 1000)
        self.assertEqual(r["without_only_rollouts"], 129 * 550)
        self.assertEqual(r["without_only_commits"], 550)
        self.assertEqual(r["saved"], 130000 + 71500 - 12900)
        opposite = difference(self.full, empty, 0)
        self.assertEqual(r["saved"], -opposite["saved"])

    def test_playback_and_integrity(self):
        early = fake([], 3293, "deadline", True)
        r = difference(early, self.full, 3000)
        self.assertEqual(r["playback"], 707)
        self.assertEqual(r["common_calls"], 0)
        self.assertEqual(r["without_only_calls"], 2)
        self.assertEqual(r["saved"], 707 + 130000 + 71500)
        self.full["path"][0]["steps"] += 10
        with self.assertRaises(ValueError):
            difference(early, self.full, 3000)


if __name__ == "__main__":
    unittest.main()
