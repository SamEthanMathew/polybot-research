"""Synthetic validation and schedule controls, without access to simulator assets."""

import hashlib
import sys
import unittest
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_blocks as phase

PAIR = ("desert-2", 0)
JOB = (*PAIR, "standard", "OB")
STREAM = 870_000_000


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def fixture():
    b, base = 1000, 12000
    labels = ("source", *phase.gen.ARMS)
    cuts = {r: dict(prefix_sha256=digest(r), checkpoint=0, matches_source=r == "standard") for r in phase.gen.ARMS}
    windows = {g: digest("window " + g) for g in labels}
    geom = dict(cut=cuts, windows={"8000": dict(**windows, differing_ticks=130)})
    q = dict(b=b, base_ms=base, eligible=True, geometry=geom)
    arms = {}
    halves = {g: [digest(g + str(i)) for i in range(2)] for g in labels}
    for arm in phase.gen.ARMS:
        ref = dict(
            reference_crossings=[3030], candidate_crossings=[3030], fresh_process_verified=True, strict_violations=[]
        )
        arms[*PAIR, arm] = dict(
            row=dict(verified=True, finish_ms=base, source_sha256=digest("src"), input_sha256=digest("full " + arm)),
            verification=ref,
        )
    probes = {}
    for mode, label in zip(("own", "exchange"), phase.gen.ARMS, strict=True):
        probes[*PAIR, "standard", mode, 8000] = dict(
            prefix_sha256=digest("standard"),
            lock_sha256=windows[label],
            handoff=dict(frame=9000, input_sha256=digest("past " + label)),
        )
    hand = dict(
        frame=5031,
        checkpoint=0,
        early=True,
        finished_during_playback=False,
        input_sha256=digest("mix before stop"),
        state_sha256=digest("state"),
        position_sha256=digest("position"),
        heading_deg=0,
    )
    row = dict(
        track=PAIR[0],
        replicate=PAIR[1],
        receiver="standard",
        order="OB",
        donor="once",
        b=b,
        h=8000,
        guide="source",
        mode="mixed",
        base_ms=base,
        guide_ms=base,
        guide_sha256=digest("src"),
        guide_window_covers_final=True,
        reference_ticks=36000,
        limit_ms=12300,
        checkpoint_limits=[5030],
        stream=STREAM,
        cap=20_000_000,
        cpu_us=1,
        wall_ms=1,
        prefix_sha256=digest("standard"),
        block_donors=["standard", "once"],
        source_blocks_sha256=halves,
        windows_sha256=windows,
        block_sha256=[halves["standard"][0], halves["once"][1]],
        lock_sha256=digest("mix"),
        lock_matches_guide=False,
        prefix_through_handoff_matches_guide=None,
        between_tape_changes=[30, 100],
        played_block_ticks=[4000, 31],
        planned_borrowed_ticks=4000,
        planned_changed_ticks=100,
        actual_borrowed_ticks=31,
        actual_changed_ticks=10,
        pure_history_sha256={arm: digest("short " + arm) for arm in phase.gen.ARMS},
        handoff=hand,
        path=[],
        terminal="deadline",
        choice=None,
        end_frame=5031,
        ticks=41031,
        finish_ms=None,
        input_sha256=None,
        verified=None,
        draws=phase.draw_counts(STREAM, 12300)[9],
    )
    args = arms, {PAIR: dict(recovery=STREAM)}, {PAIR: q}, probes
    return dict(row=row, verification=None), args


class MixedControls(unittest.TestCase):
    def test_schedule_and_payload(self):
        later = ("winter-4", 2)
        data, args = fixture()
        _, streams, pairs, _ = args
        self.assertEqual(phase.schedule(pairs), [(*PAIR, r, o) for r in phase.gen.ARMS for o in ("OB", "BO")])
        self.assertEqual(phase.schedule({**pairs, later: dict(base_ms=20000)})[0][:2], later)
        self.assertEqual(phase.bound(pairs[PAIR]), 7 * 12300 + 9000 + 4 * 517000)
        records = {arm: dict(row={}, leaked="outcome") for arm in phase.gen.ARMS}
        task = phase.payload(JOB, records, streams, pairs)
        self.assertEqual(task["pair"], {"standard": {}, "once": {}})
        self.assertEqual(set(task), {*phase.KEYS, "stream", "cap", "b", "pair"})
        self.assertEqual(task["stream"], data["row"]["stream"])
        with self.assertRaises(AssertionError):
            phase.payload((*JOB[:3], "OO"), records, streams, pairs)

    def test_early_and_tampering(self):
        data, args = fixture()
        saved = phase.validate(JOB, data, *args)
        self.assertEqual(saved["row"], data["row"])
        self.assertFalse(saved["acquisition_verifier_calls"])
        for key, value in (
            ("ticks", 41029),
            ("draws", 0),
            ("stream", 870000012),
            ("actual_borrowed_ticks", 4000),
            ("actual_changed_ticks", 32),
            ("planned_changed_ticks", 30),
            ("order", "BO"),
            ("guide", "once"),
            ("block_donors", ["once", "standard"]),
            ("checkpoint_limits", [5031]),
            ("lock_sha256", data["row"]["windows_sha256"]["once"]),
        ):
            bad = deepcopy(data)
            bad["row"][key] = value
            with self.subTest(key=key), self.assertRaises(AssertionError):
                phase.validate(JOB, bad, *args)

    def test_stops_with_same_history_must_match_prediction(self):
        data, args = fixture()
        row = data["row"]
        row["actual_changed_ticks"] = 0
        row["handoff"]["input_sha256"] = row["pure_history_sha256"]["standard"]
        with self.assertRaises(AssertionError):
            phase.validate(JOB, data, *args)

    def test_cross_prefix_and_mixture(self):
        data, args = fixture()
        entries = []
        for job in phase.schedule(args[2]):
            r, order = job[2:]
            row = deepcopy(data["row"])
            donors = [r if code == "O" else phase.other(r) for code in order]
            row.update(
                prefix_sha256=digest(r),
                block_donors=donors,
                lock_sha256=digest("".join(donors)),
                block_sha256=[row["source_blocks_sha256"][g][i] for i, g in enumerate(donors)],
            )
            entries.append(dict(job=job, row=row))
        phase.audit(entries)
        entries[-1]["row"]["lock_sha256"] = digest("wrong")
        with self.assertRaises(AssertionError):
            phase.audit(entries)
        with self.assertRaises(AssertionError):
            phase.audit(entries[:-1])


if __name__ == "__main__":
    unittest.main()
