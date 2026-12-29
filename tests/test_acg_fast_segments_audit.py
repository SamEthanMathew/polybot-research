"""Synthetic Fresh segment records from the closed coarse grid.

Invent finer digest and count partitions compatible with prior observations.
Preserve old outcomes for duplicate windows and identical early stops. Give
all other fictional rows an empty first pool. Never read the new acquisition.
"""

import hashlib
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_fast_segments_audit as audit


def fake(*args):
    return hashlib.sha256(repr(args).encode()).hexdigest()


def partition(p, ref):
    first = ref.anchors[*p, "standard", "AABB"]["row"]
    halves = first["source_blocks_sha256"]
    d3 = ref.cases[p][0]["geometry"]["windows"]["3000"]["differing_ticks"]
    d4, last = first["between_tape_changes"]
    # If an earlier fully borrowed playback was cut off, its known number
    # of changes must fit both the played and unplayed portion of the block.
    lo, hi = max(1, last - 2000), min(2000, last - 1)
    for arm, word in (("standard", "BBBB"), ("once", "AAAA")):
        r = ref.anchors[*p, arm, word]["row"]
        elapsed = r["handoff"]["frame"] - r["b"]
        n = r["actual_changed_ticks"] - d4
        if elapsed < 6000:
            lo, hi = max(lo, n), min(hi, n + 6000 - elapsed)
        elif elapsed < 8000:
            lo, hi = max(lo, n + 6000 - elapsed), min(hi, n - 1)
    if not lo <= hi:
        raise ValueError("incompatible fixture")
    third = (lo + hi) // 2
    # Make the second position identical whenever consistent with old 3/4 s counts.
    split = {}
    for name, (a, b) in halves.items():
        second = a if d4 > d3 or name != "once" else halves["standard"][0]
        # A given four-second string may occur in either half of a window.
        split[name] = [fake(a, 0), fake(second, 1), fake(b, 0), fake(b, 1)]
    return split, [d3, d4 - d3, third, last - third]


def fixture(ref):
    pieces = {p: partition(p, ref) for p in ref.cases}
    suppliers = {"A": "standard", "B": "once"}
    jobs = []
    for job in ref.schedule:
        p, arm, word = job[:2], job[2], job[3]
        split, diff = pieces[p]
        old = {w: ref.anchors[*p, arm, w] for w in audit.ANCHORS}
        anchors = {w: e["row"]["lock_sha256"] for w, e in old.items()}
        original = old["AAAA" if arm == "standard" else "BBBB"]
        donors = [suppliers[c] for c in word]
        selected = [split[g][i] for i, g in enumerate(donors)]
        equivalent = None
        for w, e in old.items():
            r = e["row"]
            n = (r["handoff"]["frame"] - r["b"] + 1999) // 2000
            if all(w[i] == word[i] or not diff[i] for i in range(n)):
                equivalent = e
        item = deepcopy(equivalent or original)
        item["job"] = list(job)
        r = item["row"]
        lock = next(
            (anchors[w] for w in audit.ANCHORS if all(a == b or not d for a, b, d in zip(w, word, diff, strict=True))),
            fake(*selected),
        )
        frame = r["handoff"]["frame"]
        if not equivalent:
            r["handoff"]["input_sha256"] = fake(r["prefix_sha256"], lock)
            r.update(
                path=[dict(a=frame, index=-1, draws=ref.draws[p][frame // 1000 + 1], steps=129)],
                terminal="no_candidate",
                ticks=r["reference_ticks"] + frame + 129,
                end_frame=frame,
                finish_ms=None,
                input_sha256=None,
                verified=None,
            )
            item.update(verification=None, acquisition_verification_replay_ticks=0, acquisition_verifier_calls=0)
        played = [min(2000, max(0, frame - r["b"] - 2000 * i)) for i in range(4)]
        borrowed = [i for i in range(4) if donors[i] != arm]
        planned = sum(diff[i] for i in borrowed)
        match = lock == r["windows_sha256"]["source"]
        own_source = ref.cases[p][0]["geometry"]["cut"][arm]["matches_source"]
        r.update(
            mode="mixed",
            donor="once" if arm == "standard" else "standard",
            order=word,
            lock_sha256=lock,
            lock_matches_guide=match,
            prefix_through_handoff_matches_guide=match and own_source if r["path"] else None,
            source_halves_sha256=r["source_blocks_sha256"],
            source_blocks_sha256=split,
            anchors_sha256=anchors,
            block_sha256=selected,
            block_donors=donors,
            planned_borrowed_ticks=2000 * len(borrowed),
            actual_borrowed_ticks=sum(played[i] for i in borrowed),
            between_tape_changes=diff,
            played_block_ticks=played,
            planned_changed_ticks=planned,
            actual_changed_ticks=r["actual_changed_ticks"] if equivalent else planned,
        )
        jobs.append(item)
    return dict(
        study="fast/segments", completed=True, parameters=ref.parameters, manifest_sha256=fake("test"), jobs=jobs
    )


class FreshSegments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = audit.reference()
        cls.doc = fixture(cls.ref)
        cls.jobs = cls.doc["jobs"]

    def changed(self, index):
        items = self.jobs.copy()
        items[index] = deepcopy(items[index])
        return dict(self.doc, jobs=items), items[index]

    def test_verify_numerical_interface(self):
        with (
            patch.object(audit, "reference", return_value=self.ref),
            patch.object(audit.fast, "_read", return_value=self.doc) as reader,
        ):
            result = audit.verify()
            reader.assert_called_once_with(audit.DIRECTORY / "segments/results.json")
        self.assertEqual(result["jobs"], 1656)
        self.assertEqual(result["reserve"], 14_034_380_784)
        self.assertEqual(result["distinct_windows_per_pair"], {8: 3, 16: 66})
        self.assertEqual(result["same_window_pairs"], 48)
        self.assertEqual(result["same_stop_only_pairs"], 2)
        self.assertEqual(result["late_crossings"], 0)
        self.assertEqual(result["finishes"], sum(e["verification"] is not None for e in self.jobs))
        direct = sum(e["row"]["base_ms"] + 3 * e["row"]["finish_ms"] for e in self.jobs if e["verification"])
        self.assertEqual(result["replay"], direct)
        self.assertEqual(result["charged"], direct + sum(e["row"]["ticks"] for e in self.jobs))

    def test_closed_schedule(self):
        alterations = [
            dict(completed=False),
            dict(study="layouts/segments"),
            dict(jobs=self.jobs[:-1]),
            dict(jobs=self.jobs[::-1]),
            dict(parameters=dict(self.ref.parameters, cap=20_000_000)),
        ]
        for alteration in alterations:
            with self.assertRaises(ValueError):
                audit.audit(dict(self.doc, **alteration), self.ref)

    def test_assignment_fields(self):
        for k, v in (
            ("anchors_sha256", {}),
            ("guide_sha256", fake("guide")),
            ("source_halves_sha256", {}),
            ("block_donors", ["standard"] * 4),
            ("block_sha256", []),
            ("prefix_sha256", fake("prefix")),
            ("checkpoint_limits", []),
            ("actual_borrowed_ticks", 3),
            ("actual_changed_ticks", 9000),
            ("planned_changed_ticks", True),
            ("played_block_ticks", [1000] * 4),
            ("stream", 0),
            ("draws", 0),
            ("limit_ms", 20000),
            ("cap", 20_000_000),
            ("order", "AAAA"),
            ("reference_ticks", 0),
        ):
            doc, e = self.changed(0)
            e["row"][k] = v
            with self.subTest(field=k), self.assertRaises(ValueError):
                audit.audit(doc, self.ref)

    def test_decision_and_work(self):
        for k in ("a", "index", "draws", "steps"):
            doc, e = self.changed(0)
            e["row"]["path"][0][k] += 1
            with self.subTest(field=k), self.assertRaises(ValueError):
                audit.audit(doc, self.ref)

    def test_matching_stop(self):
        i = next(i for i, e in enumerate(self.jobs) if e["row"]["handoff"]["early"])
        for k, v in (("frame", 1), ("early", False), ("state_sha256", fake("diverged"))):
            doc, e = self.changed(i)
            e["row"]["handoff"][k] = v
            with self.subTest(field=k), self.assertRaises(ValueError):
                audit.audit(doc, self.ref)

    def test_verification(self):
        i = next(i for i, e in enumerate(self.jobs) if e["verification"])
        for k, v in (
            ("fresh_process_verified", False),
            ("candidate_crossings", []),
            ("verification_replay_ticks", 0),
            ("strict_violations", [{}]),
        ):
            doc, e = self.changed(i)
            e["verification"][k] = v
            with self.subTest(field=k), self.assertRaises(ValueError):
                audit.audit(doc, self.ref)

    def test_earliest_change_and_duplicate_blocks(self):
        r = dict(
            b=1000, receiver="once", handoff={"frame": 9000}, block_donors=["standard", "once", "standard", "once"]
        )
        self.assertEqual(audit._history_limit(r, [7, 2, 3, 4], 123), 1123)
        r["block_donors"][:2] = ["once", "standard"]
        self.assertEqual(audit._history_limit(r, [7, 0, 3, 4], 123), 5000)
        r["handoff"]["frame"] = 4501
        self.assertEqual(audit._history_limit(r, [7, 0, 3, 4], 123), 4501)

    def test_strict_crossing_boundary(self):
        # Validate one individual replay at the last legal time, then one
        # tick later. Both records must be retained with the correct flags.
        for delay in (0, 1):
            _, e = self.changed(next(i for i, e in enumerate(self.jobs) if e["verification"]))
            key, r, fresh = tuple(e["job"]), e["row"], e["verification"]
            cp = r["handoff"]["checkpoint"]
            times = fresh["candidate_crossings"]
            j = next(i for i in range(cp, len(times) - 1) if r["checkpoint_limits"][i] + 1 < times[i + 1])
            limit = r["checkpoint_limits"][j]
            times[j] = limit + delay
            fresh["strict_violations"] = [dict(checkpoint=j, frame=limit + 1, limit=limit)] if delay else []
            r["input_sha256"] = fake("boundary", delay)
            state = audit._state(self.ref)
            parts, labels = audit.blocks._split(key, r, self.ref, state.known)
            audit._attempt(key, e, self.ref, state, r, parts, labels)
            self.assertEqual(state.stats["late_crossings"], delay)
            self.assertEqual(state.stats["segments_finishes"], 1)


if __name__ == "__main__":
    unittest.main()
