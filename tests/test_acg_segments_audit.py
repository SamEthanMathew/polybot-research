"""Artificial segment ledger built in memory, using only closed prior records.

For the tests, assign all changes in the last half to its first two seconds.
The fourth segments then coincide, creating exact scheduled duplicates with
the old arms. Invent an empty first pool for genuinely new input strings.
These are parser fixtures, not observations about the underlying controls.
"""

import hashlib
import sys
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_segments_audit as audit


def fake(*args):
    return hashlib.sha256(repr(args).encode()).hexdigest()


def fixture(ref):
    jobs = []
    for job in ref.schedule:
        t, rep, arm, code = job
        p, prefix = (t, rep), job[:3]
        old = {w: ref.anchors[*prefix, w] for w in audit.ANCHORS}
        own = "AAAA" if arm == "standard" else "BBBB"
        other = "AABB" if arm == "standard" else "BBAA"
        template = old[other]["row"]
        halves = template["source_blocks_sha256"]
        d3 = ref.cases[p][0]["geometry"]["windows"]["3000"]["differing_ticks"]
        d4, last = template["between_tape_changes"]
        diff = [d3, d4-d3, last, 0]
        split = {}
        for g, (a, b) in halves.items():
            second = a if d4 > d3 or g != "once" else halves["standard"][0]
            split[g] = [fake(a, 0), fake(second, 1), fake(b, 2), fake(3)]
        anchors = {w: e["row"]["lock_sha256"] for w, e in old.items()}
        donors = ["standard" if c == "A" else "once" for c in code]
        selected = [split[g][i] for i, g in enumerate(donors)]
        equivalent = (code[0]*2 + code[2]*2) if code[0] == code[1] or d3 == d4 else None
        entry = deepcopy(old[equivalent or own])
        entry["job"] = list(job)
        # Inherit the exact prior outcome but discard legacy diagnostics.
        r = entry["row"] = {k: entry["row"].get(k, v) for k, v in template.items()}
        if equivalent is None:
            stop = r["b"] + 8000
            lock = fake(*selected)
            r["handoff"]["input_sha256"] = fake(r["prefix_sha256"], lock)
            r.update(
                lock_sha256=lock, lock_matches_guide=False, prefix_through_handoff_matches_guide=False,
                path=[dict(a=stop, index=-1, steps=129, draws=ref.draws[p][stop//1000+1])],
                terminal="no_candidate", end_frame=stop, ticks=r["reference_ticks"]+stop+129,
                input_sha256=None, verified=None, finish_ms=None,
            )
            entry.update(verification=None, acquisition_verification_replay_ticks=0, acquisition_verifier_calls=0)
        frame = r["handoff"]["frame"]
        if frame == r["b"] + 8000:
            histories = template["pure_history_sha256"]
        else:
            # All old early exits here also have an early-borrowing mixed arm
            # at that frame, providing hashes of the two pure histories.
            alternate = "BBAA" if arm == "standard" else "AABB"
            earlier = old[alternate]["row"]
            if earlier["handoff"]["frame"] != frame:
                raise ValueError("unexpected old exposure")
            histories = earlier["pure_history_sha256"]
        played = [max(0, min(2000, frame-r["b"]-2000*i)) for i in range(4)]
        borrowed = [i for i,g in enumerate(donors) if g != arm]
        r.update(
            donor=template["donor"], mode="mixed", order=code, source_blocks_sha256=split,
            source_halves_sha256=halves, anchors_sha256=anchors, block_donors=donors, block_sha256=selected,
            between_tape_changes=diff, planned_borrowed_ticks=len(borrowed)*2000,
            planned_changed_ticks=sum(diff[i] for i in borrowed), played_block_ticks=played,
            actual_borrowed_ticks=sum(played[i] for i in borrowed), actual_changed_ticks=sum(diff[i] for i in borrowed),
            pure_history_sha256=histories,
        )
        jobs.append(entry)
    return dict(study="layouts/segments", parameters=ref.parameters, manifest_sha256=fake("test"), completed=True, jobs=jobs)


class Segments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = audit.reference()
        cls.doc = fixture(cls.ref)
        cls.jobs = cls.doc["jobs"]

    def change(self, i):
        jobs = self.jobs.copy()
        jobs[i] = deepcopy(jobs[i])
        return dict(self.doc, jobs=jobs), jobs[i]

    def test_complete_public_interface(self):
        with (patch.object(audit, "reference", return_value=self.ref),
              patch.object(audit.old, "read", return_value=self.doc) as read):
            result = audit.verify()
            read.assert_called_once_with(audit.DIRECTORY / "segments/results.json")
        self.assertEqual(result["jobs"], 1296)
        self.assertEqual(result["reserve"], 9_815_965_872)
        self.assertEqual(result["distinct_windows_per_pair"], {4: 2, 8: 52})
        self.assertEqual(result["same_window_pairs"], (2*24 + 52*8)*2)
        self.assertEqual(result["same_stop_only_pairs"], 0)
        self.assertEqual(result["late_crossings"], 0)
        self.assertEqual(result["finishes"], 185 + 2*sum(
            e["row"]["finish_ms"] is not None for k, e in self.ref.anchors.items()
            if k[:2] in (("desert-4", 1), ("desert-4", 6))
        ))
        direct = sum(e["row"]["base_ms"]+3*e["row"]["finish_ms"] for e in self.jobs if e["verification"])
        self.assertEqual(result["replay"], direct)
        self.assertEqual(result["charged"], direct + sum(e["row"]["ticks"] for e in self.jobs))

    def test_completion_counts_and_order(self):
        for bad in (dict(self.doc, completed=False), dict(self.doc, jobs=self.jobs[1:]),
                    dict(self.doc, jobs=self.jobs[::-1]), dict(self.doc, parameters=dict(self.ref.parameters, cap=1))):
            with self.assertRaises(ValueError):
                audit.audit(bad, self.ref)

    def test_sources_exposure_and_labels(self):
        for name, value in (
            ("anchors_sha256", {}), ("source_halves_sha256", {}), ("source_blocks_sha256", {}),
            ("block_donors", ["once"]*4), ("lock_sha256", fake("wrong")), ("prefix_sha256", fake("prefix")),
            ("between_tape_changes", [0]*4), ("order", "AAAA"), ("stream", 1), ("actual_changed_ticks", -1),
            ("played_block_ticks", [2000]*3), ("actual_borrowed_ticks", 999), ("guide", "once"),
            ("reference_ticks", 1000), ("checkpoint_limits", [123]), ("limit_ms", 300), ("ticks", 0),
        ):
            doc, e = self.change(0)
            e["row"][name] = value
            with self.subTest(name=name), self.assertRaises(ValueError):
                audit.audit(doc, self.ref)

    def test_paths_and_duplicate_controls(self):
        for field in ("a", "draws", "index", "steps"):
            doc, e = self.change(0)
            e["row"]["path"][0][field] += 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit.audit(doc, self.ref)
        doc, e = self.change(0)
        e["row"]["handoff"]["state_sha256"] = fake("changed state")
        with self.assertRaisesRegex(ValueError, "equal history"):
            audit.audit(doc, self.ref)

    def test_guard_and_verification(self):
        deadline = next(i for i, e in enumerate(self.jobs) if e["row"]["terminal"] == "deadline")
        doc, e = self.change(deadline)
        e["row"]["handoff"]["early"] = False
        with self.assertRaisesRegex(ValueError, "playback status"):
            audit.audit(doc, self.ref)
        finish = next(i for i, e in enumerate(self.jobs) if e["verification"])
        for name, value in (("fresh_process_verified", False), ("candidate_crossings", []), ("strict_violations", [{}]),
                            ("verification_replay_ticks", 0)):
            doc, e = self.change(finish)
            e["verification"][name] = value
            with self.subTest(name=name), self.assertRaises(ValueError):
                audit.audit(doc, self.ref)

    def test_interrupted_last_block(self):
        q = dict(b=1000, geometry={"windows": {"3000": {"differing_ticks": 20}}})
        case = q, {}, {("standard", "once"): dict(first_difference_ms=43)}, 0
        # Received first and third blocks own. At 6,005 elapsed, three of the
        # seven eventual changes in the borrowed fourth block have occurred.
        partial = dict(handoff=dict(frame=7005), actual_changed_ticks=23)
        families = {"standard": {"ABAB": {"row": partial}}}
        profile = audit._profile(("test", 0), case, [10, 20, 30, 7], families)
        self.assertEqual(profile[6005], 63)
        partial["actual_changed_ticks"] = 26
        with self.assertRaisesRegex(ValueError, "impossible partial"):
            audit._profile(("test", 0), case, [10, 20, 30, 7], families)

    def test_strict_crossing_boundary(self):
        # A successful suffix can cross one tick late. Require an exact report
        # of the discrepancy without silently reclassifying the attempt.
        for delay in (0, 1):
            _, e = self.change(next(i for i, job in enumerate(self.jobs) if job["verification"]))
            job, r, fresh = tuple(e["job"]), e["row"], e["verification"]
            r["input_sha256"] = fake("example suffix", delay)
            ref = self.ref
            known = ref.known.copy()
            parts, anchors = audit._split(job[:2], r, ref, known)
            times = fresh["candidate_crossings"]
            cp = next(
                i for i in range(r["handoff"]["checkpoint"], len(times)-1)
                if times[i+1] > r["checkpoint_limits"][i] + 1
            )
            limit = r["checkpoint_limits"][cp]
            fresh["candidate_crossings"][cp] = limit + delay
            fresh["strict_violations"] = [dict(checkpoint=cp, frame=limit+1, limit=limit)] if delay else []
            work = Counter()
            audit._attempt(job, e, ref, r, parts, anchors, known, work)
            self.assertEqual(work["late_crossings"], delay)
            self.assertEqual(work["segments_finishes"], 1)


if __name__ == "__main__":
    unittest.main()
