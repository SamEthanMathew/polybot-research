"""Numerical schedule tests using the fixed prediction inputs and synthetic outcomes."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_more_retries_audit as audit


def synthetic(job, ctx, terminal="no_candidate"):
    row = deepcopy(ctx["predictions"][job[:3]])
    receiver = job[2]
    label = ctx["labels"][job[:2]][job[3]]
    geo = ctx["eligible"][job[:2]]["geometry"]
    windows = geo["windows"]["8000"]
    reference = ctx["generated"][(*job[:2], "standard")]["verification"]["reference_crossings"]
    start, t = row["b"] + 8000, row["base_ms"]
    limit = t + 300
    draws = audit.counts(label, limit)
    frame = row["handoff"]["frame"]
    early = row["handoff"]["early"]
    if early:
        terminal = "deadline"
    match = windows[row["donor"]] == windows["source"]
    finish = limit if terminal == "finish" else None
    row.update(round_no=job[3], stream=label, guide="source", guide_ms=t,
               guide_sha256=row["guide_sha256"]["source"], guide_window_covers_final=True,
               limit_ms=limit, checkpoint_limits=[x + 2000 for x in reference],
               lock_matches_guide=match, cap=audit.CAP,
               prefix_through_handoff_matches_guide=None if early else geo["cut"][receiver]["matches_source"] and match,
               terminal=terminal, draws=draws[start // 1000], path=[], end_frame=frame, finish_ms=finish,
               verified=True if finish else None, input_sha256="b" * 64 if finish else None)
    if terminal == "no_candidate":
        row["path"].append(dict(a=start, index=-1, draws=draws[start // 1000 + 1], steps=129))
    if terminal in ("limit", "finish"):
        row["end_frame"] = limit
        for a in range(start, limit, 1000):
            steps = 129 * min(limit - a, 4000) + min(limit - a, 1000)
            row["path"].append(dict(a=a, index=128, draws=draws[a // 1000 + 1], steps=steps))
    if terminal == "limit":
        row["cutoff"] = dict(frame=limit, finished=False, checkpoint=len(reference),
                             input_sha256="a" * 64, state_sha256="b" * 64, fields_sha256="c" * 64,
                             handoff_fields_sha256="d" * 64, recording_sha256="e" * 64)
    row["ticks"] = row["reference_ticks"] + frame + sum(d["steps"] for d in row["path"])
    v = None
    if finish:
        v = dict(fresh_process_verified=True, reference_crossings=list(reference),
                 candidate_crossings=list(reference), strict_violations=[],
                 verifier_calls=1, verification_replay_ticks=t + 2 * finish, cpu_us=1, wall_ms=1)
    return dict(job=list(job), row=row, verification=v, status="completed", wall_ms=1,
                acquisition_verification_replay_ticks=finish or 0, acquisition_verifier_calls=int(bool(finish)))


class RetryAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = audit.context()
        cls.job = next(job for job in cls.ctx["jobs"] if not cls.ctx["predictions"][job[:3]]["handoff"]["early"])

    def test_spacing_and_draw_envelope(self):
        starts = self.ctx["starts"]
        fresh = [v for seq in self.ctx["labels"].values() for v in seq[1:]]
        self.assertEqual((len(starts), len(set(fresh))), (2170, 162))
        self.assertEqual((min(fresh), max(fresh)), (874_000_000, 876_053_000))
        ring = 2**32
        inverse = pow(0x6D2B79F5, -1, ring)
        distance = min(abs(((s - t) * inverse + ring // 2) % ring - ring // 2)
                       for index, s in enumerate(fresh) for t in starts + fresh[:index])
        self.assertEqual(distance, self.ctx["minimum_distance"])
        self.assertEqual(self.ctx["max_draws"], 42829)

    def test_coverage_and_playback(self):
        jobs = self.ctx["jobs"]
        entries = [synthetic(j, self.ctx) for j in jobs]
        summary = audit.check_entries(entries, self.ctx)
        self.assertEqual(summary["terminals"], {"deadline": 33, "no_candidate": 291})
        self.assertEqual(summary["totals"]["replay_ticks"], 0)
        with self.assertRaises(ValueError):
            audit.check_entries(entries[:-1], self.ctx)
        with self.assertRaises(ValueError):
            audit.check_entries(entries[::-1], self.ctx)
        early = next(e for e in entries if e["row"]["terminal"] == "deadline")
        early["row"]["handoff"]["frame"] += 1
        with self.assertRaises(ValueError):
            audit.check_entries(entries, self.ctx)

    def test_full_reserve_and_cutoff(self):
        r = synthetic(self.job, self.ctx, "finish")
        charge = audit.check_job(self.job, r, self.ctx)
        self.assertEqual(r["row"]["ticks"] + charge, audit.ceiling(r["row"]))
        e = synthetic(self.job, self.ctx, "limit")
        self.assertEqual(audit.check_job(self.job, e, self.ctx), 0)
        e["row"]["cutoff"]["recording_sha256"] = "x" * 64
        with self.assertRaises(ValueError):
            audit.check_job(self.job, e, self.ctx)

    def test_strict_audit(self):
        e = synthetic(self.job, self.ctx, "finish")
        v = e["verification"]
        candidate = v["candidate_crossings"]
        candidate[0] += 2001
        for index in range(1, len(candidate)):
            candidate[index] = max(candidate[index], candidate[index-1])
        with self.assertRaises(ValueError):
            audit.check_job(self.job, e, self.ctx)
        v["strict_violations"] = [
            dict(checkpoint=i, frame=actual, limit=expected + 2000)
            for i, (actual, expected) in enumerate(zip(candidate, v["reference_crossings"]))
            if actual > expected + 2000
        ]
        audit.check_job(self.job, e, self.ctx)
        v["verification_replay_ticks"] -= 1
        with self.assertRaises(ValueError):
            audit.check_job(self.job, e, self.ctx)

    def test_tampered_metadata(self):
        e = synthetic(self.job, self.ctx)
        for change in [
            dict(stream=e["row"]["stream"] + 1), dict(guide="once"), dict(guide_sha256="a" * 64),
            dict(cap=audit.CAP - 1), dict(verified=True), dict(input_sha256="c" * 64),
            dict(draws=1), dict(ticks=1), dict(finish_ms=1234), dict(terminal="limit"),
            dict(cutoff={}), dict(round_no=4), dict(choice=None)
        ]:
            item = deepcopy(e)
            item["row"].update(change)
            with self.subTest(key=next(iter(change))), self.assertRaises(ValueError):
                audit.check_job(self.job, item, self.ctx)
        for change in [dict(index=0), dict(index=-2), dict(draws=1), dict(steps=128), dict(a=1)]:
            item = deepcopy(e)
            item["row"]["path"][0].update(change)
            with self.subTest(key=next(iter(change))), self.assertRaises(ValueError):
                audit.check_job(self.job, item, self.ctx)

    def test_private_fields_and_duplicate_keys(self):
        for data in ['{"x":1,"x":2}', '{"row":{"recording":"X"}}', '{"cutoff_recording":"X"}']:
            with self.assertRaises(ValueError):
                json.loads(data, object_pairs_hook=audit.public)


if __name__ == "__main__":
    unittest.main()
