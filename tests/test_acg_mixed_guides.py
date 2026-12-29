"""Synthetic tests of the extra mixed-guide assignments and validation."""

import sys
import unittest
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_mixed_guides as phase
import test_acg_blocks as prior


def fixture(guide="once", finish=False, same=False):
    source, (arms, streams, pairs, _) = prior.fixture()
    raw = source["row"]
    ref = arms[*prior.PAIR, guide]["row"]
    if same:
        ref["input_sha256"] = raw["guide_sha256"]
    if finish:
        raw["handoff"].update(frame=9000, checkpoint=1, early=False)
        raw.update(
            terminal="finish",
            end_frame=9150,
            finish_ms=9150,
            verified=True,
            path=[
                dict(a=9000, index=0, steps=129 * 200 + 150, draws=phase.blocks.draw_counts(prior.STREAM, 12300)[10])
            ],
            ticks=36000 + 9000 + 129 * 200 + 150,
            input_sha256=prior.digest("finish"),
            prefix_through_handoff_matches_guide=False,
            played_block_ticks=[4000, 4000],
            actual_borrowed_ticks=4000,
            actual_changed_ticks=100,
            choice={"score": 1},
        )
        source["verification"] = dict(
            fresh_process_verified=True,
            verification_replay_ticks=12000 + 2 * 9150,
            verifier_calls=1,
            candidate_crossings=[2900],
            reference_crossings=[3030],
            strict_violations=[],
            cpu_us=1,
        )
    job = *prior.JOB, guide
    anchors = {prior.JOB: source}
    data = deepcopy(source)
    data["row"].update(guide=guide, guide_sha256=ref["input_sha256"], guide_ms=ref["finish_ms"])
    if finish:
        data["row"]["recording"] = "synthetic"
        data["verification"]["cpu_us"] = 22
    return job, data, (arms, streams, pairs, anchors)


class MixedGuideChecks(unittest.TestCase):
    def test_schedule_and_child_inputs(self):
        job, _, (arms, streams, pairs, _) = fixture()
        expected = [
            (*prior.PAIR, r, o, g) for r in ("standard", "once") for o in ("OB", "BO") for g in ("standard", "once")
        ]
        self.assertEqual(phase.schedule(pairs), expected)
        records = {r: {"row": dict.fromkeys(phase.GENERATION)} for r in phase.GUIDES}
        for rec in records.values():
            rec["row"]["source_outcome"] = "not permitted"
        payload = phase.payload(job, records, streams, pairs)
        self.assertEqual(set(payload), {*phase.KEYS, "b", "stream", "pair", "cap"})
        self.assertEqual(payload["guide"], "once")
        self.assertEqual(payload["stream"], prior.STREAM)
        self.assertNotIn("source_outcome", payload["pair"]["standard"])
        self.assertEqual(arms[*prior.PAIR, "once"]["row"]["finish_ms"], 12000)
        with self.assertRaises(AssertionError):
            phase.payload((*job[:-1], "source"), records, streams, pairs)

    def test_exact_early_exit_control(self):
        job, data, args = fixture()
        checked = phase.validate(job, data, *args)
        self.assertEqual(checked["row"]["terminal"], "deadline")
        self.assertEqual(checked["acquisition_verifier_calls"], 0)
        for field in (
            "choice",
            "planned_changed_ticks",
            "draws",
            "pure_history_sha256",
            "checkpoint_limits",
            "path",
            "block_sha256",
            "guide_sha256",
            "input_sha256",
            "actual_borrowed_ticks",
        ):
            bad = deepcopy(data)
            bad["row"][field] = "altered"
            with self.subTest(field=field), self.assertRaises(AssertionError):
                phase.validate(job, bad, *args)
        altered = deepcopy(data)
        altered["row"]["handoff"]["state_sha256"] = prior.digest("different")
        with self.assertRaises(AssertionError):
            phase.validate(job, altered, *args)

    def test_search_may_change_for_distinct_guide(self):
        job, data, args = fixture(finish=True)
        data["row"]["path"][0]["index"] = 11
        data["row"]["input_sha256"] = prior.digest("another successful input")
        reduced = phase.validate(job, data, *args)
        self.assertNotIn("recording", reduced["row"])
        self.assertEqual(reduced["acquisition_verification_replay_ticks"], 9150)
        for field in ("draws", "a", "steps"):
            bad = deepcopy(data)
            bad["row"]["path"][0][field] += 1
            with self.subTest(field=field), self.assertRaises(AssertionError):
                phase.validate(job, bad, *args)

    def test_equal_guide_control_requires_same_work_and_path(self):
        job, data, args = fixture("standard", finish=True, same=True)
        phase.validate(job, data, *args)
        for key in ("index", "steps"):
            bad = deepcopy(data)
            bad["row"]["path"][0][key] += 1
            bad["row"]["ticks"] += int(key == "steps")
            with self.subTest(key=key), self.assertRaises(AssertionError):
                phase.validate(job, bad, *args)

    def test_manifest_rejects_missing_guide_or_reordered_jobs(self):
        rows = []
        _, _, (_, _, pairs, _) = fixture()
        for job in phase.schedule(pairs):
            _, data, _ = fixture(job[-1])
            rec, order, guide = job[-3:]
            row = data["row"]
            donors = [rec if c == "O" else phase.blocks.other(rec) for c in order]
            row.update(
                receiver=rec,
                order=order,
                guide=guide,
                prefix_sha256=prior.digest(rec),
                block_donors=donors,
                lock_sha256=prior.digest("".join(donors)),
                block_sha256=[row["source_blocks_sha256"][g][i] for i, g in enumerate(donors)],
            )
            row["handoff"]["input_sha256"] = prior.digest(rec + order)
            rows.append(dict(job=job, **data))
        phase.audit(rows)
        for broken in (rows[:-1], rows[::-1]):
            with self.assertRaises(AssertionError):
                phase.audit(broken)


if __name__ == "__main__":
    unittest.main()
