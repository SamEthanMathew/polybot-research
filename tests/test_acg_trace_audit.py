"""Use closed controls plus synthetic projections. Never read a diagnostic output."""

import hashlib
import json
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_trace_audit as audit


def digest(label):
    return hashlib.sha256(label.encode()).hexdigest()


def synthetic(job, entry):
    old = entry["row"]
    three = {k: deepcopy(old[k]) for k in audit.COMMON if k in old}
    h = three["handoff"]
    three.update(
        order=job[-1],
        traces=3,
        ticks=old["reference_ticks"] + h["frame"],
        regions=dict(
            size=227,
            end=208,
            header_matches_id=True,
            header_sha256=digest("header"),
            fields_sha256=digest("fields"),
            tail_sha256=h["state_sha256"],
            numeric_sha256=digest("numeric"),
        ),
    )
    one = deepcopy(three)
    one.update({k: deepcopy(old[k]) for k in audit.SEARCH})
    one.update(traces=1, reference_ticks=old["base_ms"], ticks=old["ticks"] - old["reference_ticks"] + old["base_ms"])
    check = old["base_ms"] + 3 * old["finish_ms"] if old["finish_ms"] else 0
    return dict(
        job=list(job),
        status="completed",
        wall_ms=2,
        three=three,
        row=one,
        verification=deepcopy(entry["verification"]),
        charged_ticks=one["ticks"] + three["ticks"] + check,
        acquisition_verification_replay_ticks=old["finish_ms"] or 0,
        acquisition_verifier_calls=int(bool(check)),
    )


class TraceAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = audit.sources()
        cls.data = dict(
            study="layouts/trace-control",
            completed=True,
            manifest_sha256=digest("synthetic"),
            parameters=audit.parameters(),
            jobs=[synthetic(k, e) for k, (e, _) in cls.old.items()],
        )
        cls.i = next(i for i, e in enumerate(cls.data["jobs"]) if e["row"]["verified"])

    def copy_job(self):
        rows = self.data["jobs"].copy()
        rows[self.i] = deepcopy(rows[self.i])
        return dict(self.data, jobs=rows), rows[self.i]

    def test_complete_projection(self):
        def closed_only(name):
            self.assertEqual(name, "trace-control")
            return self.data, digest("fake")

        with (
            patch.object(audit, "sources", return_value=self.old),
            patch.object(audit, "load", closed_only),
            patch.object(Path, "is_file", return_value=False),
        ):
            summary = audit.verify()
        json.dumps(summary, allow_nan=False)
        self.assertEqual(summary["differences"], [])
        counts = summary["counts"]
        for k in (
            "cases",
            "old_three_handoff",
            "old_one_exposed",
            "one_three_numeric",
            "path",
            "decisions_and_outcome",
        ):
            self.assertEqual(counts[k], 432)
        self.assertEqual(counts["old_decisions"], 3624)
        self.assertEqual(counts["verification"], 185)
        self.assertEqual(counts["matched_strict_violations"], 185)
        self.assertEqual(counts["late_crossings"], 0)
        self.assertEqual(summary["terminals"]["one"], dict(finish=185, no_candidate=201, deadline=24, limit=22))
        self.assertEqual(len(summary["groups"]), 7)
        self.assertEqual(sum(g["old"]["n"] for g in summary["groups"]), 35)
        for group in summary["groups"]:
            self.assertGreater(group["old"]["state"], 1)
            self.assertEqual(group["three"]["tail"], group["old"]["state"])
            self.assertEqual(group["one"]["fields"], 1)
        w = summary["work"]
        self.assertEqual(w["old_search"], 1_615_847_202)
        self.assertEqual(w["one_search"], w["old_search"])
        self.assertEqual(w["old"] - w["one"], 19_974_672)
        self.assertEqual(w["charged"], w["one"] + w["three"] + w["replay"])
        self.assertEqual(w["verifier_calls"], 370)

    def test_differences_remain_visible(self):
        data, e = self.copy_job()
        e["three"]["regions"].update(header_sha256=digest("different"), header_matches_id=False)
        e["three"]["handoff"]["state_sha256"] = digest("raw")
        e["row"]["path"][0]["index"] = (e["row"]["path"][0]["index"] + 1) % 129
        e["row"]["input_sha256"] = digest("other finish")
        out = audit.audit(data, self.old)
        c = out["counts"]
        self.assertEqual((c["old_three_handoff"], c["old_three_exposed"], c["old_three_state"]), (431, 432, 431))
        self.assertEqual((c["one_three_header"], c["three_header_matches_id"]), (431, 431))
        self.assertEqual((c["path"], c["path_index"], c["path_a"], c["finish_input"]), (431, 431, 432, 184))
        self.assertEqual(out["differences"][0]["changed_decisions"], [0])

    def test_another_terminal_is_a_result(self):
        data, e = self.copy_job()
        r = e["row"]
        d = r["path"][0]
        d.update(index=-1, steps=129)
        r.update(
            path=[d],
            terminal="no_candidate",
            end_frame=d["a"],
            verified=None,
            input_sha256=None,
            finish_ms=None,
            ticks=r["reference_ticks"] + d["a"] + 129,
        )
        e.update(
            acquisition_verification_replay_ticks=0,
            acquisition_verifier_calls=0,
            verification=None,
            charged_ticks=e["three"]["ticks"] + r["ticks"],
        )
        c = audit.audit(data, self.old)["counts"]
        self.assertEqual((c["paired_finish"], c["terminal"], c["outcome"]), (184, 431, 431))

    def test_checkpoint_shift_is_counted_but_bad_proof_is_rejected(self):
        data, e = self.copy_job()
        proof = e["verification"]
        actual = proof["candidate_crossings"]
        self.assertGreater(actual[-1], e["row"]["handoff"]["frame"] + 1)
        actual[-1] -= 1
        e["row"]["input_sha256"] = digest("different valid replay")
        counts = audit.audit(data, self.old)["counts"]
        self.assertEqual((counts["matched_candidate_crossings"], counts["verification"]), (184, 184))
        proof["strict_violations"] = [dict(checkpoint=0, frame=0, limit=0)]
        with self.assertRaisesRegex(ValueError, "strict crossing audit"):
            audit.audit(data, self.old)

    def test_one_late_crossing_is_distinct_from_matching_proofs(self):
        # Move one post-handoff checkpoint strictly past its limit, leaving the rest unchanged.
        data = deepcopy(self.data)
        for entry in data["jobs"]:
            r, v = entry["row"], entry["verification"]
            if v is None:
                continue
            crossings = v["candidate_crossings"]
            for i, limit in enumerate(r["checkpoint_limits"][:-1]):
                if r["handoff"]["frame"] < crossings[i] <= limit and limit + 1 < crossings[i + 1]:
                    crossings[i] = limit + 1
                    v["strict_violations"] = [dict(checkpoint=i, frame=limit + 1, limit=limit)]
                    counts = audit.audit(data, self.old)["counts"]
                    self.assertEqual(counts["late_crossings"], 1)
                    self.assertEqual(counts["matched_strict_violations"], 184)
                    self.assertEqual(counts["matched_candidate_crossings"], 184)
                    return
        self.fail("no suitable post-handoff checkpoint")

    def test_invalid_grid(self):
        for bad in (
            dict(self.data, jobs=self.data["jobs"][::-1]),
            dict(self.data, completed=False),
            dict(self.data, parameters=dict(audit.parameters(), plan_sha256=digest("other"))),
        ):
            with self.assertRaises(ValueError):
                audit.audit(bad, self.old)

    def test_invalid_record(self):
        for field, value in [
            ("three.regions.end", 226),
            ("three.regions.size", 228),
            ("row.regions.numeric_sha256", "a"),
            ("row.lock_sha256", digest("wrong donor")),
            ("row.stream", 0),
            ("row.draws", 1),
            ("row.traces", 3),
            ("row.traces", True),
            ("row.path.0.draws", 1),
            ("row.path.0.steps", 0),
            ("row.path.0.index", -1),
            ("row.path.0.a", 1000),
            ("three.reference_ticks", 0),
            ("three.handoff.frame", 0),
            ("row.checkpoint_limits", []),
            ("row.terminal", "limit"),
            ("verification.verification_replay_ticks", 2),
            ("verification.candidate_crossings", [1]),
            ("verification.fresh_process_verified", False),
            ("acquisition_verifier_calls", 0),
            ("charged_ticks", 0),
            ("row.recording", "forbidden"),
        ]:
            data, target = self.copy_job()
            *keys, last = field.split(".")
            for k in keys:
                target = target[int(k) if k.isdigit() else k]
            target[last] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit.audit(data, self.old)


if __name__ == "__main__":
    unittest.main()
