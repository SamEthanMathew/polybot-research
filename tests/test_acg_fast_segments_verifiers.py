"""Synthetic Fresh four-block ledgers and mock verifier replies. No runtime or file I/O."""

import hashlib
import io
import json
import sys
import unittest
from contextlib import contextmanager, redirect_stdout
from copy import deepcopy
from itertools import product
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_browser_worker as chrome
import acg_fast_segments_verifiers as study
import acg_fast_verifiers as local
import acg_fixed_runs as fixed

base = study.base
# The public schedule from Appendix Table S85 and Figure S10. Outcomes below are synthetic.
TRACKS = {
    "desert-1": (25009, "013567"),
    "desert-2": (28062, "0234567"),
    "desert-4": (21640, "0124567"),
    "desert-5": (28911, "016"),
    "summer-1": (22010, "1235"),
    "summer-2": (15152, "01234567"),
    "summer-3": (20152, "013457"),
    "summer-5": (49577, "012346"),
    "summer-6": (36920, "125"),
    "winter-2": (26669, "0134567"),
    "winter-4": (19246, "012457"),
    "winter-5": (18148, "012567"),
}
ORDERS = ["AAAB", "AABA", "ABAA", "ABAB", "ABBA", "ABBB", "BAAA", "BAAB", "BABA", "BABB", "BBAB", "BBBA"]


def dump(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def answers(n):
    if not n:
        return base.empty()
    return dict(
        gjs=dict(version=base.GJS, elapsed_ms=5, answers=[True, False, False] * n),
        browser=dict(
            assets=list(base.ASSETS),
            chrome=base.CHROME,
            ready=True,
            restricted=True,
            elapsed_ms=7,
            answers=[True, False, False] * n,
        ),
    )


def record(job, success, early):
    track, rep, arm, order = job
    t = TRACKS[track][0]
    finish = t - 10 if success else None
    # Synthetic identical donor controls. Every label must still be verified.
    d = base.fingerprint([track, rep])
    row = dict(
        track=track,
        replicate=rep,
        receiver=arm,
        order=order,
        guide="source",
        cap=27_000_000,
        mode="mixed",
        h=8000,
        base_ms=t,
        guide_ms=t,
        limit_ms=t + 300,
        handoff=dict(early=early),
        checkpoint_limits=[3000],
        source_blocks_sha256={s: [d] * 4 for s in ("standard", "once", "source")},
        source_halves_sha256={s: [d] * 2 for s in ("standard", "once", "source")},
        anchors_sha256=dict.fromkeys(("AAAA", "AABB", "BBAA", "BBBB"), d),
        block_donors=["standard" if c == "A" else "once" for c in order],
        block_sha256=[d] * 4,
        finish_ms=finish,
        verified=True if success else None,
        input_sha256=base.fingerprint([track, arm]) if success else None,
        terminal="finish" if success else "deadline" if early else "limit",
        end_frame=finish or (3001 if early else t + 300),
    )
    verification = None
    if success:
        verification = dict(
            fresh_process_verified=True,
            verifier_calls=1,
            verification_replay_ticks=t + 2 * finish,
            strict_violations=[],
            reference_crossings=[1000],
            candidate_crossings=[1100],
        )
    return dict(
        job=job,
        status="completed",
        wall_ms=10,
        row=row,
        verification=verification,
        acquisition_verification_replay_ticks=finish or 0,
        acquisition_verifier_calls=int(success),
    )


@contextmanager
def synthetic(mode="ordinary"):
    """Virtual source, manifest, dispatch and all 1,656 job files, in memory."""
    plan = b"synthetic plan"
    schedule = [
        [track, int(index), arm, order]
        for track in sorted(TRACKS, key=lambda t: -TRACKS[t][0])
        for index, arm, order in product(TRACKS[track][1], ("standard", "once"), ORDERS)
    ]
    params = dict(plan_sha256=sha(plan), guide="source", h=8000, block_ms=2000, orders=ORDERS, cap=27_000_000)
    manifest = dump(dict(study=study.SOURCE, schedule=schedule, parameters=params))
    seal = sha(manifest)
    source = dict(study=study.SOURCE, manifest_sha256=seal, completed=True, parameters=params, jobs=[])
    dispatch = dict(completed=True, manifest_sha256=seal, jobs=[])
    vault = {study.PLAN: plan, study.RAW / "manifest.json": manifest}
    for i, job in enumerate(schedule):
        success = mode == "all" or (mode == "ordinary" and (i < 12 or 144 <= i < 156))
        entry = record(job, success, not success and i >= 1644)
        source["jobs"].append(entry)
        data = dict(row=dict(entry["row"]), verification=entry["verification"])
        if success:
            data["row"]["recording"] = "alternative" if i == 1 else entry["row"]["input_sha256"]
        blob = dump(dict(job=job, manifest_sha256=seal, data=data))
        vault[study.RAW / f"job-{i:04d}.json"] = blob
        dispatch["jobs"].append(dict(job=job, private_sha256=sha(blob), status="completed", wall_ms=10))
    vault[study.PARENT] = dump(source)
    dispatch["result_sha256"] = sha(vault[study.PARENT])
    vault[study.RAW / "dispatch.json"] = dump(dispatch)
    with (
        patch.object(study, "PLAN_SHA", sha(plan)),
        patch.object(Path, "read_bytes", new=lambda path: vault[path]),
    ):
        yield source, vault


def replies():
    jobs, _, _, params = study.inventory()
    entries = [
        dict(job=list(key), wall_ms=14, status="completed", **study.validate(items, answers(len(items))))
        for key, items in jobs.items()
    ]
    return dict(study=study.PHASE, parameters=params, completed=True, manifest_sha256=sha(b"verify"), jobs=entries)


class FreshSegmentVerifiers(unittest.TestCase):
    def test_planned_source_schedule_and_runtime_pins(self):
        self.assertEqual(study.SOURCE, "fast/segments")
        self.assertEqual(study.PHASE, "fast/verify-segments")
        self.assertEqual(study.PLAN, study.ROOT / "docs/research/acg-followup/fast/segments-plan.md")
        self.assertEqual(study.PLAN_SHA, "198ef591e7d060189f7744fa988b4e34fbe4f113725808296f44e12795796340")
        self.assertEqual(study.ORDERS, ORDERS)
        with synthetic() as (source, _):
            schedule = [entry["job"] for entry in source["jobs"]]
            self.assertEqual(len(schedule), 1656)
            self.assertEqual(sha(dump(schedule)), study.SCHEDULE_SHA)
            _, _, _, params = study.inventory()
            self.assertEqual(
                (params["chrome"], params["gjs"], params["playwright"]), ("151.0.7922.34", 18002, "1.64.1")
            )
            self.assertEqual((params["max_workers"], params["batch"], params["timeout_seconds"]), (2, 8, 300))

    def test_repeated_cases_keep_all_targets(self):
        with synthetic() as (source, vault):
            labels = study.successful(source)
            self.assertEqual(list(labels), [f"segments/{i}" for i in (*range(12), *range(144, 156))])
            jobs, tapes, files, params = study.inventory(private=True)
            self.assertEqual(set(files), set(vault))
            self.assertEqual(params["parent_sha256"], sha(vault[study.PARENT]))
            self.assertEqual(params["plan_sha256"], sha(vault[study.PLAN]))
            self.assertEqual((params["labels"], params["distinct"], len(tapes)), (24, 2, 3))
            self.assertEqual(params["offsets"], [0, -1, 1])
            self.assertEqual([len(items) for items in jobs.values()], [8, 4, 8, 4])
            observed = set()
            for (track, _), items in jobs.items():
                payload = local.requests(items, tapes)
                self.assertEqual(len(payload), 3 * len(items))
                for i, item in enumerate(items):
                    (label,) = item["labels"]
                    expected, frame, key = labels[label]
                    self.assertEqual(track, expected)
                    self.assertNotIn(label, observed)
                    observed.add(label)
                    recording = "alternative" if label == "segments/1" else key
                    self.assertEqual(
                        payload[3 * i : 3 * i + 3], [dict(recording=recording, target=frame + dt) for dt in (0, -1, 1)]
                    )
            self.assertEqual(observed, set(labels))
            data = replies()
            self.assertEqual(data["parameters"], params)
            vault[study.TARGET] = dump(data)
            for path in files:
                if path.is_relative_to(study.RAW):
                    del vault[path]
            self.assertEqual(
                study.verify(),
                dict(total=24, distinct=2, responses=dict(gjs=[24, 0, 0], browser=[24, 0, 0]), mismatches=[]),
            )

    def test_none_or_all_successful(self):
        for mode, n, unique, batches in (("empty", 0, 0, 1), ("all", 1656, 24, 207)):
            with self.subTest(mode=mode), synthetic(mode) as (_, vault):
                jobs, _, _, _ = study.inventory(private=True)
                self.assertEqual(len(jobs), batches)
                if mode == "empty":
                    self.assertEqual(jobs, {("empty", 0): []})
                vault[study.TARGET] = dump(replies())
                result = study.verify()
                self.assertEqual((result["total"], result["distinct"]), (n, unique))
                self.assertEqual(result["responses"], dict(gjs=[n, 0, 0], browser=[n, 0, 0]))

    def test_bad_source_metadata_or_assignment(self):
        with synthetic() as (source, _):
            edits = (
                lambda d: d.update(completed=False),
                lambda d: d.update(study="layouts/segments"),
                lambda d: d["parameters"].update(cap=20_000_000),
                lambda d: d["parameters"].update(block_ms=4000),
                lambda d: d["jobs"].pop(),
                lambda d: d["jobs"].reverse(),
                lambda d: d["jobs"][0]["job"].__setitem__(3, "AAAA"),
                lambda d: d["jobs"][0]["row"].update(order="BBBB"),
                lambda d: d["jobs"][0]["row"].update(cap=20_000_000),
                lambda d: d["jobs"][12]["row"].update(block_donors=["once"] * 4),
                lambda d: d["jobs"][0]["row"]["block_sha256"].__setitem__(0, sha(b"other")),
                lambda d: d["jobs"][11]["row"]["anchors_sha256"].update(AAAA=sha(b"other")),
                lambda d: d["jobs"][12]["row"]["source_halves_sha256"]["source"].pop(),
                lambda d: d["jobs"][0]["verification"].update(fresh_process_verified=False),
                lambda d: d["jobs"][0]["row"].update(finish_ms=1),
                lambda d: d["jobs"][0].update(acquisition_verifier_calls=0),
                lambda d: d["jobs"][0].update(acquisition_verifier_calls=True),
                lambda d: d["jobs"][-1].update(status="pending"),
                lambda d: d["jobs"][-1]["row"].update(terminal="limit"),
            )
            for i, edit in enumerate(edits):
                # Alter one virtual case or its schedule without copying 1,656 rows per check.
                broken = dict(source, parameters=dict(source["parameters"]), jobs=list(source["jobs"]))
                for index in (0, 11, 12, -1):
                    broken["jobs"][index] = deepcopy(broken["jobs"][index])
                edit(broken)
                with self.subTest(mutation=i), self.assertRaises(ValueError):
                    study.successful(broken)

    def test_late_checkpoint_success_is_still_verified(self):
        with synthetic() as (source, _):
            check = source["jobs"][0]["verification"]
            check["candidate_crossings"] = [3001]
            with self.assertRaises(ValueError):
                study.successful(source)
            check["strict_violations"] = [dict(checkpoint=0, frame=3001, limit=3000)]
            self.assertIn("segments/0", study.successful(source))

    def test_private_digest_and_recording_checks_include_failures(self):
        with synthetic() as (_, vault):
            dispatch_path = study.RAW / "dispatch.json"
            for i in (0, 1655):
                path = study.RAW / f"job-{i:04d}.json"
                with self.subTest(i=i), patch.dict(vault, {path: vault[path] + b" "}):
                    with self.assertRaisesRegex(ValueError, "parent job digest"):
                        study.inventory(private=True)
                    saved = json.loads(vault[path])
                    if i == 0:
                        del saved["data"]["row"]["recording"]
                    else:
                        saved["data"]["row"]["recording"] = "unexpected"
                    vault[path] = dump(saved)
                    dispatch = json.loads(vault[dispatch_path])
                    dispatch["jobs"][i]["private_sha256"] = sha(vault[path])
                    vault[dispatch_path] = dump(dispatch)
                    with self.assertRaisesRegex(ValueError, "encoding|recording"):
                        study.inventory(private=True)

    def test_cross_runtime_mismatches_identify_the_exact_occurrence(self):
        with synthetic() as (_, vault):
            data = replies()
            first = data["jobs"][0]
            first["gjs"]["answers"][3:6] = [False, True, True]
            first["browser"]["answers"][7] = True
            vault[study.TARGET] = dump(data)
            result = study.verify()
            self.assertEqual(result["responses"], dict(gjs=[23, 1, 1], browser=[24, 1, 0]))
            self.assertEqual(
                [(x["backend"], x["id"], x["offset"], x["accepted"]) for x in result["mismatches"]],
                [("gjs", first["ids"][1], dt, dt != 0) for dt in (0, -1, 1)] + [("browser", first["ids"][2], -1, True)],
            )

    def test_public_chain_and_batch_integrity(self):
        with synthetic() as (_, vault):
            data = replies()
            vault[study.TARGET] = dump(data)
            for path in (study.PLAN, study.PARENT):
                with patch.dict(vault, {path: vault[path] + b" "}), self.assertRaises(ValueError):
                    study.verify()
            edits = (
                lambda d: d.update(study="layouts/verify-segments"),
                lambda d: d["parameters"].update(parent_sha256=sha(b"bad")),
                lambda d: d["parameters"]["offsets"].reverse(),
                lambda d: d["jobs"].pop(),
                lambda d: d["jobs"].reverse(),
                lambda d: d["jobs"][0]["ids"].reverse(),
                lambda d: d["jobs"][0].update(recording="private"),
                lambda d: d["jobs"][0]["browser"].update(restricted=False),
                lambda d: d["jobs"][0]["browser"].update(chrome="wrong"),
                lambda d: d["jobs"][0]["browser"]["answers"].pop(),
                lambda d: d["jobs"][0]["gjs"]["answers"].__setitem__(0, 1),
                lambda d: d["jobs"][0]["gjs"].update(version=1),
            )
            for i, edit in enumerate(edits):
                changed = deepcopy(data)
                edit(changed)
                vault[study.TARGET] = dump(changed)
                with self.subTest(mutation=i), self.assertRaises(ValueError):
                    study.verify()

    def test_mocked_acquisition_isolates_before_both_workers(self):
        with synthetic():
            events = []

            def run(track, requests, exe, cache):
                self.assertTrue(events)
                self.assertEqual((exe, cache), ("dummy", chrome.CACHE))
                self.assertEqual(len(requests), 24)
                events.append("run")
                return answers(8)

            with (
                patch.object(fixed, "baseline_files", return_value=[]),
                patch.object(fixed, "make_manifest", return_value={}) as manifest,
                patch.object(fixed, "FixedStudy") as factory,
                patch.object(local, "runtime_files", return_value=("dummy", [])),
                patch.object(chrome, "secure_network", side_effect=lambda: events.append("isolate")),
                patch.object(local, "run_batch", side_effect=run),
            ):
                _, acquire, check, finish = study.prepare()
                self.assertEqual(factory.call_args.args[0], "fast/verify-segments")
                self.assertEqual(manifest.call_args.kwargs["max_workers"], 2)
                self.assertIn(Path(local.__file__), manifest.call_args.args[2])
                self.assertIn(Path(base.__file__), manifest.call_args.args[2])
                self.assertIn(Path(__file__).resolve(), manifest.call_args.args[2])
                jobs = manifest.call_args.args[1]
                reduced = check(jobs[0], acquire(jobs[0]))
                self.assertEqual(events, ["isolate", "run"])
                self.assertEqual(set(reduced), {"ids", "gjs", "browser"})
                finish([dict(job=list(job)) for job in jobs])
                with self.assertRaises(ValueError):
                    finish([])

    def test_cli_check_before_and_after(self):
        with (
            synthetic() as (_, vault),
            patch.object(sys, "argv", ["segments", "check"]),
            patch.object(study.os, "chdir"),
            patch.object(Path, "exists", new=lambda path: path in vault),
            patch.object(study, "prepare", side_effect=AssertionError("unexpected runtime access")),
        ):
            output = io.StringIO()
            with redirect_stdout(output):
                study.main()
            params = json.loads(output.getvalue(), object_pairs_hook=base.public_object)
            self.assertEqual((params["labels"], params["distinct"], params["batches"]), (24, 2, 4))
            data = replies()
            data["jobs"][0]["browser"]["answers"][2] = True
            vault[study.TARGET] = dump(data)
            output = io.StringIO()
            with (
                patch.object(study, "_private", side_effect=AssertionError("unexpected private access")),
                redirect_stdout(output),
                self.assertRaisesRegex(SystemExit, "preserved"),
            ):
                study.main()
            self.assertEqual(json.loads(output.getvalue())["mismatches"][0]["offset"], 1)


if __name__ == "__main__":
    unittest.main()
