"""Pre-acquisition regression tests for identical guides and conditional charging."""

import sys
import unittest
from collections import Counter
from copy import deepcopy
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_finish_report as finish
import acg_layout_audit as audit
import acg_layout_recover as recover
import acg_layout_verifiers as checks


def examples():
    pair = ("desert-2", 0)
    data = {}
    for a, m, h, g in product(audit.ARMS, audit.MODES, audit.HORIZONS, audit.GUIDES):
        key = (*pair, a, m, h, g)
        row = dict(
            guide=g,
            b=1000,
            h=h,
            guide_sha256="c" * 64,
            guide_ms=19000,
            handoff=dict(frame=h + 1000, input_sha256="d" * 64, early=False, finished_during_playback=False),
            lock_sha256="d" * 64,
            path=[dict(index=3, a=1000 + h, draws=h + 2000)],
            draws=h + 1000,
            terminal="limit",
            end_frame=19300,
            ticks=40000,
        )
        if g == "source":
            fields = ("input_sha256", "state_sha256", "fields_sha256", "handoff_fields_sha256", "recording_sha256")
            row.update(cutoff=dict(frame=19300, finished=False, **{k: "d" * 64 for k in fields}))
        data[key] = dict(job=list(key), row=row)
    return pair, data


class ExpandedControls(unittest.TestCase):
    def test_identical_guides(self):
        pair, data = examples()
        recover.audit(list(data.values()))
        audit.check_matches(data, pair, Counter())
        changed = deepcopy(data)
        changed[*pair, "standard", "own", 3000, "once"]["row"]["ticks"] -= 1
        with self.assertRaises(AssertionError):
            recover.audit(list(changed.values()))
        with self.assertRaises(ValueError):
            audit.check_matches(changed, pair, Counter())

    def test_digest_preserved_for_same_windows(self):
        pair, data = examples()
        del data[*pair, "once", "own", 8000, "source"]["row"]["cutoff"]["input_sha256"]
        with self.assertRaises(AssertionError):
            recover.audit(list(data.values()))
        with self.assertRaises(KeyError):
            audit.check_matches(data, pair, Counter())

    def test_no_trials(self):
        blank = finish.aggregate({}, {})
        self.assertIsNone(blank["overall"]["policies"]["timely"]["saved_pct"])
        self.assertEqual(blank["overall"]["first"], 0)
        self.assertEqual(blank["overall"]["acquired_records"], 0)
        for cols, header, rows in finish.tables(blank).values():
            self.assertEqual(len(cols), len(header))
            self.assertTrue(all(len(row) == len(cols) for row in rows))

    def test_branch_and_billing(self):
        a = dict(ticks=1700, endpoint=dict(finished=False, frame=22000))
        b = dict(ticks=217600, endpoint=dict(finished=True, frame=21300))
        c = dict(ticks=300000, endpoint=dict(finished=True, frame=21200))
        example = dict(aligned=a, extra=b, standard=c, gate=False, T=20000, setup=40300)
        self.assertEqual(finish.outcome(example, "timely"), (0, None, "skipped"))
        self.assertEqual(finish.outcome(example, "full"), (219300, 21300, "extra"))
        self.assertEqual(finish.outcome(example, "standard"), (300000, 21200, "standard"))
        example["gate"] = True
        d = finish.compare([example], "timely", 1000000, example["setup"])
        self.assertEqual((d["both"], d["faster"], d["slower"], d["time_difference_ms"]), (1, 0, 1, 100))
        self.assertEqual(d["steps_saved"], 80700)
        example.update(aligned=dict(ticks=1580, endpoint=dict(finished=True, frame=21880)), extra=None)
        self.assertEqual(finish.outcome(example, "full"), (1580, 21880, "aligned"))

    def test_reply_inventory(self):
        keys = [("13/now", 12841, "a" * 64)]
        gjs = dict(version=18002, elapsed_ms=5800, answers=[True, False, False])
        native = dict(
            chrome=checks.chrome.VERSION,
            assets=["", *checks.chrome.ASSETS],
            ready=True,
            restricted=True,
            elapsed_ms=5200,
            answers=[False, True, False],
        )
        row = checks.validate(keys, dict(gjs=gjs, browser=native))
        self.assertEqual(row["ids"], ["13/now"])
        self.assertEqual(row["browser"]["answers"], [False, True, False])
        native["answers"].pop()
        with self.assertRaises(ValueError):
            checks.validate(keys, dict(gjs=gjs, browser=native))


if __name__ == "__main__":
    unittest.main()
