"""Synthetic checks for the reduced placement audit. No engine or recordings."""

import unittest

from tools import acg_placement_audit as audit


class PlacementChecks(unittest.TestCase):
    def test_partially_played_blocks(self):
        # Uneven change counts on both sides of each comparison boundary.
        differences = {0, 995, 1001, 2999, 3000, 3998, 4000, 4001, 4010, 7999}
        totals = tuple(sum(t < cut for t in differences) for cut in (1000, 3000, 8000))
        half = (6, 4)
        for order in audit.ORDERS:
            for elapsed in (0, 1, 999, 1000, 1001, 2999, 3000, 3999, 4000, 4001, 5000, 7999, 8000):
                expected = [t for t in range(elapsed) if order[int(t >= 4000)] == "B"]
                used, low, high = audit.changed_bounds(elapsed, half, totals, order)
                self.assertEqual(used, len(expected))
                count = len(differences.intersection(expected))
                self.assertLessEqual(low, count)
                self.assertGreaterEqual(high, count)
                if elapsed in (0, 1000, 3000, 4000, 8000):
                    self.assertEqual((low, high), (count, count))
        # Seeing 3,999 ticks omits at most one of the six early changes.
        self.assertEqual(audit.changed_bounds(3999, half, totals, "BO"), (3999, 5, 6))
        with self.assertRaises(ValueError):
            audit.changed_bounds(4000, (3, 7), totals, "BO")

    def test_receiver_and_window_pairings(self):
        # A receiver can win both placements while the other wins neither.
        # Matching on the mixed window then produces two discordant outcomes.
        pair = ("fixture", 1, 2)
        keys = [pair + (arm,) for arm in ("standard", "once")]
        rows = {}
        for receiver, before, after, outcome in (("standard", "AB", "BA", "finish"),
                                                  ("once", "BA", "AB", "limit")):
            for order, window in (("OB", before), ("BO", after)):
                rows[pair + (receiver, order)] = dict(terminal=outcome, lock_sha256=window)
        receiver = audit.contrast(keys, rows)
        window = audit.contrast(keys, rows, same_tape=True)
        self.assertEqual(receiver["paired"], dict(both=1, OB_only=0, BO_only=0, neither=1))
        self.assertEqual(window["paired"], dict(both=0, OB_only=1, BO_only=1, neither=0))
        self.assertEqual(receiver["OB_minus_BO_pp"], window["OB_minus_BO_pp"])
        rows[pair + ("once", "BO")]["lock_sha256"] = "wrong"
        with self.assertRaises(ValueError):
            audit.contrast(keys, rows, same_tape=True)

    def test_finish_during_playback_is_not_an_empty_pool(self):
        self.assertEqual(audit.stage(dict(terminal="finish", finished_during_playback=True, path=[])),
                         "playback_finish")
        self.assertEqual(audit.stage(dict(terminal="no_candidate", path=[{}])), "first_empty")
        self.assertEqual(audit.stage(dict(terminal="no_candidate", path=[{}, {}])), "later_empty")


if __name__ == "__main__":
    unittest.main()
