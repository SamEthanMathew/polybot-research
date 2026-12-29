"""Synthetic checks of the 1,656-row stream inventory. No runtime or ledger access."""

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
import acg_fixed_runs as fixed
import acg_streams_verifiers as driver
import acg_streams_verifiers_audit as audit

base = audit.base


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def packed(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def answers(n):
    if not n:
        return base.empty()
    return dict(
        gjs=dict(version=base.GJS, elapsed_ms=4, answers=[True, False, False] * n),
        browser=dict(
            chrome=base.CHROME,
            elapsed_ms=7,
            assets=list(base.ASSETS),
            restricted=True,
            ready=True,
            answers=[True, False, False] * n,
        ),
    )


def verified(batches, params):
    rows = [
        dict(job=list(key), wall_ms=12, status="completed", **base.checked(items, answers(len(items))))
        for key, items in batches.items()
    ]
    return dict(
        study=audit.PHASE, completed=True, manifest_sha256=digest(b"verification"), parameters=params, jobs=rows
    )


def attempt(key, stream, t, early, identity=None):
    track, rep, arm, order = key
    f = t - 10 if identity else None
    row = dict(
        track=track,
        replicate=rep,
        receiver=arm,
        order=order,
        stream=stream,
        base_ms=t,
        h=8000,
        guide="source",
        checkpoint_limits=[3000],
        handoff=dict(early=early, state_sha256=base.fingerprint(key)),
        terminal="finish" if f else "deadline" if early else "limit",
        end_frame=f or (3001 if early else t + 300),
        finish_ms=f,
        input_sha256=identity,
        verified=True if f else None,
    )
    check = None
    if f:
        check = dict(
            verification_replay_ticks=t + 2 * f,
            fresh_process_verified=True,
            verifier_calls=1,
            reference_crossings=[1000],
            candidate_crossings=[2234],
            strict_violations=[],
        )
    return dict(
        status="completed",
        wall_ms=5,
        row=row,
        verification=check,
        acquisition_verifier_calls=int(bool(f)),
        acquisition_verification_replay_ticks=f or 0,
    )


@contextmanager
def synthetic(mode="ordinary"):
    """Full-size in-memory fixture, with complete failures and duplicate encodings."""
    tracks = base.TRACKS[:12]
    times = {track: 12_000 + i * 100 for i, track in enumerate(tracks)}
    pairs = sorted((t, r) for r, t in list(product(range(8), tracks))[:69])
    starts = [
        dict(track=t, replicate=r, round=k, stream=500 + i) for i, (k, (t, r)) in enumerate(product((1, 2, 3), pairs))
    ]
    by_round = {(s["track"], s["replicate"], s["round"]): s["stream"] for s in starts}
    original, repeats = [], []
    for p, pair in enumerate(sorted(pairs, key=lambda u: (-times[u[0]], u))):
        t = times[pair[0]]
        for k, arm, order in product((1, 2, 3), base.ARMS, base.ORDERS):
            key = (*pair, arm, order)
            early = p * 8 + base.ARMS.index(arm) * 4 + base.ORDERS.index(order) >= 518
            if k == 1:
                original.append(dict(job=list(key), **attempt(key, p, t, early)))
            i = len(repeats)
            identity = None
            if mode == "all" and not early:
                identity = base.fingerprint(i)
            if mode == "ordinary" and i in (0, 1, 8, 9, 16, 17, 40):
                identity = base.fingerprint(p)
            data = attempt(key, by_round[*pair, k], t, early, identity)
            repeats.append(dict(job=[*key, k], **data))
    inherited = dict(generation_sha256=digest(b"generation"), decisions_sha256=digest(b"decisions"))
    play = dict(
        study="fast/play",
        completed=True,
        manifest_sha256=digest(b"play"),
        jobs=original,
        parameters=dict(plan_sha256=base.PLAN_SHA, **inherited),
    )
    play_hash = digest(packed(play))
    plan = b"synthetic plan"
    params = dict(plan_sha256=digest(plan), parent_sha256=play_hash, streams=starts, **inherited)
    manifest = dict(study="fast/streams", parameters=params, schedule=[e["job"] for e in repeats])
    seal = digest(packed(manifest))
    streams = dict(study="fast/streams", completed=True, manifest_sha256=seal, jobs=repeats, parameters=params)
    vault = {
        audit.PLAN: plan,
        audit.OUT / "play/results.json": packed(play),
        audit.OUT / "streams/results.json": packed(streams),
        driver.RAW / "manifest.json": packed(manifest),
    }
    parent = digest(packed(streams))
    status = dict(completed=True, result_sha256=parent, manifest_sha256=seal, jobs=[])
    for i, entry in enumerate(repeats):
        private = dict(row=dict(entry["row"]), verification=entry["verification"])
        if private["row"]["verified"]:
            # One successful occurrence has a second synthetic encoding of identical inputs.
            private["row"]["recording"] = "variant" if i == 1 else private["row"]["input_sha256"]
        blob = packed(dict(manifest_sha256=seal, job=entry["job"], data=private))
        vault[driver.RAW / f"job-{i:04d}.json"] = blob
        status["jobs"].append(dict(job=entry["job"], wall_ms=5, status="completed", private_sha256=digest(blob)))
    vault[driver.RAW / "dispatch.json"] = packed(status)
    with (
        patch.object(audit, "PLAN_SHA", digest(plan)),
        patch.object(audit, "PLAY_SHA", play_hash),
        patch.object(audit, "LABEL_SHA", digest(packed(starts))),
        patch.object(Path, "read_bytes", new=lambda path: vault[path]),
    ):
        yield play, streams, parent, vault


class StreamVerifierTests(unittest.TestCase):
    def test_all_three_rounds_complete_inventory_and_public_reconstruction(self):
        with synthetic() as (play, streams, parent, vault):
            self.assertEqual((len(play["jobs"]), len(streams["jobs"])), (552, 1656))
            successes = audit.successful(play, streams)
            self.assertEqual(set(successes), {f"streams/{i}" for i in (0, 1, 8, 9, 16, 17, 40)})
            batches, tapes, files, params = driver.inventory()
            self.assertEqual(params["parent_sha256"], parent)
            self.assertEqual(params["plan_sha256"], audit.PLAN_SHA)
            self.assertEqual((params["labels"], params["distinct"], params["encodings"]), (7, 2, 3))
            self.assertEqual(len(tapes), 3)
            self.assertEqual(set(files), set(vault))
            self.assertEqual(params["offsets"], [0, -1, 1])
            for items in batches.values():
                requests = driver.local.requests(items, tapes)
                self.assertEqual([e["target"] for e in requests], [x["frame"] + d for x in items for d in (0, -1, 1)])
            vault[audit.TARGET] = packed(verified(batches, params))
            for path in files:
                if path.is_relative_to(driver.RAW):
                    del vault[path]
            result = audit.verify()
            self.assertEqual(result["requests_per_runtime"], 9)
            self.assertEqual(result["by_phase"], {"streams": 7})
            self.assertEqual(result["responses"], dict(gjs=[3, 0, 0], browser=[3, 0, 0]))
            self.assertEqual(result["nominal_ticks_per_runtime"], 9 * 13_090)
            self.assertEqual(result["mismatches"], [])

    def test_full_and_empty_sources(self):
        for mode, count in (("all", 1554), ("empty", 0)):
            with self.subTest(mode=mode), synthetic(mode) as (_, _, _, vault):
                batches, _, _, params = driver.inventory()
                self.assertEqual((params["labels"], params["encodings"]), (count, count))
                self.assertTrue(all(len(items) <= 8 for items in batches.values()))
                if not count:
                    self.assertEqual(batches, {("empty", 0): []})
                vault[audit.TARGET] = packed(verified(batches, params))
                self.assertEqual(audit.verify()["responses"], {k: [count, 0, 0] for k in base.RUNTIMES})

    def test_large_batch_count_can_exceed_original_verifier_reserve(self):
        labels = {
            f"streams/{i}": (track, 16000, base.fingerprint(i))
            for i, track in enumerate(t for t in base.TRACKS[:12] for _ in range(129))
        }
        schedule = base.batches(labels, {k: v[2] for k, v in labels.items()})
        parent = digest(b"streams")
        data = verified(schedule, audit.parameters(parent, labels, schedule))
        self.assertEqual(audit.verify_responses(data, labels, parent)["batches"], 204)

    def test_reject_wrong_or_incomplete_stream_grid(self):
        with synthetic() as (play, streams, _, _):
            changes = (
                lambda d: d.update(completed=False),
                lambda d: d["parameters"].update(parent_sha256=digest(b"other")),
                lambda d: d["parameters"]["streams"][0].update(stream=2),
                lambda d: d["jobs"].pop(),
                lambda d: d["jobs"].reverse(),
                lambda d: d["jobs"][0]["job"].__setitem__(-1, True),
                lambda d: d["jobs"][0].update(acquisition_verifier_calls=True),
                lambda d: d["jobs"][0].update(wall_ms=-1),
                lambda d: d["jobs"][8]["row"].update(stream=3),
                lambda d: d["jobs"][16]["row"]["handoff"].update(state_sha256=digest(b"other")),
                lambda d: d["jobs"][40]["verification"].update(fresh_process_verified=False),
                lambda d: d["jobs"][0]["verification"].update(reference_crossings=[1001]),
                lambda d: d["jobs"][1]["row"].update(verified=None),
                lambda d: d["jobs"][-1]["row"].update(terminal="limit"),
            )
            for i, change in enumerate(changes):
                invalid = deepcopy(streams)
                change(invalid)
                with self.subTest(mutation=i), self.assertRaises(ValueError):
                    audit.successful(play, invalid)

    def test_success_with_a_strict_crossing_violation_remains_in_scope(self):
        with synthetic() as (play, streams, _, _):
            check = streams["jobs"][1]["verification"]
            check["candidate_crossings"] = [3001]
            with self.assertRaises(ValueError):
                audit.successful(play, streams)
            check["strict_violations"] = [dict(checkpoint=0, frame=3001, limit=3000)]
            self.assertIn("streams/1", audit.successful(play, streams))

    def test_source_integrity_includes_private_failures(self):
        with synthetic() as (_, _, _, vault):
            job = driver.RAW / "job-1655.json"
            vault[job] += b" "
            with self.assertRaisesRegex(ValueError, "source digest"):
                driver.inventory()
            # Even with a corresponding dispatch digest, a failed job cannot hide a recording.
            path = driver.RAW / "dispatch.json"
            dispatch = json.loads(vault[path])
            original = json.loads(vault[job])
            original["data"]["row"]["recording"] = "unexpected"
            vault[job] = packed(original)
            dispatch["jobs"][-1]["private_sha256"] = digest(vault[job])
            vault[path] = packed(dispatch)
            with self.assertRaisesRegex(ValueError, "unmatched recording"):
                driver.inventory()
            dispatch["completed"] = False
            vault[path] = packed(dispatch)
            with self.assertRaisesRegex(ValueError, "unfinished"):
                driver.inventory()

    def test_mismatches_survive_and_wrong_shapes_fail(self):
        with synthetic() as (play, streams, parent, _):
            labels = audit.successful(play, streams)
            jobs, _, _, params = driver.inventory()
            data = verified(jobs, params)
            first = data["jobs"][0]
            first["gjs"]["answers"][:3] = [False, True, True]
            first["browser"]["answers"][1] = True
            report = audit.verify_responses(data, labels, parent)
            self.assertEqual(report["responses"], dict(gjs=[2, 1, 1], browser=[3, 1, 0]))
            self.assertEqual(
                [(m["backend"], m["offset"]) for m in report["mismatches"]],
                [("gjs", 0), ("gjs", -1), ("gjs", 1), ("browser", -1)],
            )
            mutations = (
                lambda d: d["parameters"].update(parent_sha256=digest(b"bad")),
                lambda d: d["parameters"]["offsets"].reverse(),
                lambda d: d["jobs"][0]["browser"].update(restricted=False),
                lambda d: d["jobs"][0]["browser"]["answers"].pop(),
                lambda d: d["jobs"][0]["gjs"]["answers"].__setitem__(0, 0),
                lambda d: d["jobs"][0]["encodings"][0]["labels"].pop(),
                lambda d: d["jobs"][0]["encodings"][0].update(frame=123),
                lambda d: d["jobs"][0]["encodings"][0].update(encoding_sha256=digest(b"changed")),
                lambda d: d["jobs"][0]["ids"].reverse(),
            )
            for i, edit in enumerate(mutations):
                altered = deepcopy(data)
                edit(altered)
                with self.subTest(mutation=i), self.assertRaises(ValueError):
                    audit.verify_responses(altered, labels, parent)

    def test_dispatch_applies_isolation_before_any_local_process(self):
        with synthetic() as (_, _, parent, _):
            events = []

            def run(track, payload, exe, cache):
                events.append("run")
                self.assertEqual((exe, cache), ("fake-gjs", chrome.CACHE))
                self.assertEqual(len(payload), 9)
                return answers(3)

            with (
                patch.object(fixed, "baseline_files", return_value=[]),
                patch.object(fixed, "make_manifest", return_value={}) as manifest,
                patch.object(fixed, "FixedStudy") as factory,
                patch.object(driver.local, "runtime_files", return_value=("fake-gjs", [])),
                patch.object(chrome, "secure_network", side_effect=lambda: events.append("isolate")),
                patch.object(driver.local, "run_batch", side_effect=run),
            ):
                _, acquire, validate, finish = driver.prepare()
                self.assertEqual(factory.call_args.args[0], "fast/verify-streams")
                self.assertEqual(manifest.call_args.kwargs["parent_sha256"], parent)
                self.assertIn(Path(base.__file__), manifest.call_args.args[2])
                self.assertIn(Path(driver.local.__file__), manifest.call_args.args[2])
                (job,) = manifest.call_args.args[1]
                entry = validate(job, acquire(job))
                finish([dict(job=list(job), **entry)])
                self.assertEqual(events, ["isolate", "run"])
                with self.assertRaises(ValueError):
                    finish([])

    def test_check_before_verification_reports_only_counts_and_pins(self):
        with synthetic() as (_, _, parent, vault):
            output = io.StringIO()
            with (
                patch.object(sys, "argv", ["verifiers", "check"]),
                patch.object(driver.os, "chdir"),
                patch.object(Path, "exists", new=lambda path: path in vault),
                patch.object(driver, "prepare", side_effect=AssertionError("unexpected runtime preparation")),
                redirect_stdout(output),
            ):
                driver.main()
            report = json.loads(output.getvalue(), object_pairs_hook=base.public_object)
            self.assertEqual(report["parent_sha256"], parent)
            self.assertEqual((report["batches"], report["labels"], report["encodings"]), (1, 7, 3))
            self.assertEqual(report["offsets"], [0, -1, 1])
            self.assertNotIn("variant", output.getvalue())

    def test_changed_public_inputs_are_detected(self):
        with synthetic() as (_, _, _, vault):
            batches, _, _, params = driver.inventory()
            vault[audit.TARGET] = packed(verified(batches, params))
            for path in (audit.PLAN, audit.OUT / "play/results.json", audit.OUT / "streams/results.json"):
                with self.subTest(path=path), patch.dict(vault, {path: vault[path] + b" "}):
                    with self.assertRaises(ValueError):
                        audit.verify()
            # A private field must fail even if it does not affect the batch count.
            data = json.loads(vault[audit.TARGET])
            data["jobs"][0]["recording"] = "unexpected"
            vault[audit.TARGET] = packed(data)
            with self.assertRaisesRegex(ValueError, "private field"):
                audit.verify()

    def test_public_check_skips_inventory_and_fails_on_disagreement(self):
        with synthetic() as (_, _, _, vault):
            batches, _, _, params = driver.inventory()
            data = verified(batches, params)
            data["jobs"][0]["browser"]["answers"][2] = True
            vault[audit.TARGET] = packed(data)
            output = io.StringIO()
            with (
                patch.object(sys, "argv", ["verifiers", "check"]),
                patch.object(driver.os, "chdir"),
                patch.object(Path, "exists", return_value=True),
                patch.object(driver, "inventory", side_effect=AssertionError("unexpected private access")),
                redirect_stdout(output),
                self.assertRaisesRegex(SystemExit, "preserved"),
            ):
                driver.main()
            self.assertEqual(json.loads(output.getvalue())["mismatches"][0]["offset"], 1)


if __name__ == "__main__":
    unittest.main()
