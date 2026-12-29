"""Synthetic cross-runtime inventory and Boolean-response tests, entirely in memory."""

import hashlib
import json
import sys
import unittest
from copy import deepcopy
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_fast_verifiers as driver
import acg_fast_verifiers_audit as audit


def digest(x):
    return hashlib.sha256(str(x).encode()).hexdigest()


def source(phase, jobs, **params):
    return dict(
        study="fast/" + phase,
        completed=True,
        manifest_sha256=digest("source" + phase),
        parameters=dict(plan_sha256=audit.PLAN_SHA, **params),
        jobs=jobs,
    )


def row(pair, finish, **extra):
    t, r = pair
    f, d = finish if finish is not None else (None, None)
    settings = dict(
        track=t,
        replicate=r,
        base_ms=10000,
        terminal="finish" if f else "limit",
        finish_ms=f,
        input_sha256=d,
        verified=True if f else None,
        **extra,
    )
    check = (
        dict(
            fresh_process_verified=True,
            verifier_calls=1,
            verification_replay_ticks=10000 + 2 * f,
            strict_violations=[],
            reference_crossings=[1000],
            candidate_crossings=[3000],
        )
        if f
        else None
    )
    return dict(
        row=settings,
        verification=check,
        acquisition_verifier_calls=int(bool(f)),
        acquisition_verification_replay_ticks=f or 0,
    )


def fixture(empty=False):
    generated, qualifications, play = [], [], []
    solutions = {"standard": (9920, digest("A")), "once": (9970, digest("B"))}
    for number, pair in enumerate(audit.PAIRS):
        good = number == 0 and not empty
        for a in audit.ARMS:
            item = row(pair, solutions[a] if good else None, arm=a, first_split=0)
            generated.append(dict(job=[*pair, a], status="completed", **item))
        full = []
        if good:
            for r, d in product(audit.ARMS, repeat=2):
                outcome = solutions[r] if r == d else ((10400, digest("C")) if r == "once" else None)
                full.append(row(pair, outcome, receiver=r, donor=d))
            for r, order in product(audit.ARMS, audit.ORDERS):
                outcome = solutions["standard"] if r == "standard" and order in ("OO", "OB") else None
                played = row(pair, outcome, receiver=r, order=order, guide="source", h=8000)
                play.append(dict(job=[*pair, r, order], status="completed", **played))
        q = dict(track=pair[0], replicate=pair[1], base_ms=10000, b=1000, eligible=good, full=full)
        qualifications.append(dict(job=list(pair), status="completed", qualification=q))
    refs = dict.fromkeys(audit.TRACKS, [10000, 11000])
    ret = dict(
        generation=source("generation", generated, references=refs),
        qualification=source("qualification", qualifications),
    )
    if play:
        ret["play"] = source("play", play)
    hashes = {p: audit.fingerprint(v) for p, v in ret.items()}
    return ret, hashes


def encodings(labels):
    # An alternate synthetic serialization of play/1 decodes to the same input.
    return {label: digest("variant" if label == "play/1" else sig) for label, (_, _, sig) in labels.items()}


def answers(n):
    if not n:
        return audit.empty()
    return dict(
        gjs=dict(version=audit.GJS, elapsed_ms=10, answers=[True, False, False] * n),
        browser=dict(
            chrome=audit.CHROME,
            assets=list(audit.ASSETS),
            ready=True,
            restricted=True,
            elapsed_ms=20,
            answers=[True, False, False] * n,
        ),
    )


def ledger(labels, hashes, encoded):
    schedule = audit.batches(labels, encoded)
    jobs = []
    for k, v in schedule.items():
        jobs.append(dict(job=list(k), status="completed", wall_ms=31, **audit.checked(v, answers(len(v)))))
    return dict(
        study=audit.PHASE,
        completed=True,
        manifest_sha256=digest("verify"),
        parameters=audit.parameters(hashes, labels, schedule),
        jobs=jobs,
    )


class FastVerifierTests(unittest.TestCase):
    def test_one_label_per_success_and_offline_public_entry(self):
        data, hashes = fixture()
        labels = audit.successful(data)
        self.assertEqual(
            set(labels),
            {
                "generation/0",
                "generation/1",
                "qualification/0/0",
                "qualification/0/2",
                "qualification/0/3",
                "play/0",
                "play/1",
            },
        )
        verified = ledger(labels, hashes, encodings(labels))
        with (
            patch.object(audit, "sources", return_value=(data, hashes)),
            patch.object(audit, "read", return_value=verified),
        ):
            result = audit.verify()
        self.assertEqual((result["total"], result["distinct"], result["encodings"]), (7, 3, 4))
        self.assertEqual(result["by_phase"], dict(generation=2, qualification=3, play=2))
        self.assertEqual(result["responses"], {"gjs": [4, 0, 0], "browser": [4, 0, 0]})
        self.assertEqual(result["mismatches"], [])
        self.assertEqual(result["nominal_ticks_per_runtime"], 3 * (9920 + 9920 + 9970 + 10400))
        self.assertEqual(result["requests_per_runtime"], 12)

    def test_empty_and_no_play(self):
        data, hashes = fixture(empty=True)
        labels = audit.successful(data)
        self.assertEqual(labels, {})
        saved = ledger(labels, hashes, {})
        self.assertEqual(saved["jobs"][0]["job"], ["empty", 0])
        self.assertEqual(audit.verify_responses(saved, labels, hashes)["requests_per_runtime"], 0)
        saved["jobs"][0]["browser"]["ready"] = True
        with self.assertRaises(ValueError):
            audit.verify_responses(saved, labels, hashes)

    def test_reject_incomplete_source_ledgers(self):
        data, _ = fixture()
        for phase in audit.PARENTS:
            invalid = deepcopy(data)
            invalid[phase]["jobs"].pop()
            with self.subTest(phase=phase), self.assertRaises(ValueError):
                audit.successful(invalid)
        data["qualification"]["jobs"][0]["qualification"]["full"].pop()
        with self.assertRaises(ValueError):
            audit.successful(data)

    def test_changed_full_finish_and_strict_eligibility(self):
        data, _ = fixture()
        broken = deepcopy(data)
        broken["qualification"]["jobs"][0]["qualification"]["full"][0]["row"]["input_sha256"] = digest("bad")
        with self.assertRaises(ValueError):
            audit.successful(broken)
        data["generation"]["jobs"][0]["verification"]["strict_violations"] = [{"checkpoint": 1}]
        with self.assertRaises(ValueError):
            audit.successful(data)

    def test_tardy_whole_replay_still_checked_if_verified(self):
        data, _ = fixture()
        fresh = data["qualification"]["jobs"][0]["qualification"]["full"][2]["verification"]
        fresh["candidate_crossings"] = [3001]
        with self.assertRaises(ValueError):
            audit.successful(data)
        fresh["strict_violations"] = [dict(checkpoint=0, frame=3001, limit=3000)]
        self.assertIn("qualification/0/2", audit.successful(data))

    def test_closed_private_chain_without_disk_or_runtime_access(self):
        history, hashes = fixture()
        labels = audit.successful(history)
        vault = {}

        def save(path, value):
            blob = json.dumps(value, sort_keys=True).encode()
            vault[path] = blob
            return hashlib.sha256(blob).hexdigest()

        for phase, ledger_data in history.items():
            folder = driver.RAW / phase
            seal = save(
                folder / "manifest.json",
                dict(
                    study=ledger_data["study"],
                    parameters=ledger_data["parameters"],
                    schedule=[e["job"] for e in ledger_data["jobs"]],
                ),
            )
            ledger_data["manifest_sha256"] = seal
            jobs = []
            for i, entry in enumerate(ledger_data["jobs"]):
                entry["wall_ms"] = 12
                if phase == "qualification":
                    data = deepcopy(entry["qualification"])
                    arms = data["full"]
                else:
                    data = deepcopy({k: entry[k] for k in ("row", "verification")})
                    arms = [data]
                for (label, _), arm in zip(audit.slots(phase, i, entry), arms, strict=True):
                    if label in labels:
                        arm["row"]["recording"] = "variant" if label == "play/1" else arm["row"]["input_sha256"]
                signature = save(folder / f"job-{i:04d}.json", dict(manifest_sha256=seal, job=entry["job"], data=data))
                jobs.append(dict(status="completed", job=entry["job"], wall_ms=12, private_sha256=signature))
            hashes[phase] = audit.fingerprint(ledger_data)
            save(
                folder / "dispatch.json",
                dict(completed=True, manifest_sha256=seal, result_sha256=hashes[phase], jobs=jobs),
            )
        with (
            patch.object(audit, "sources", return_value=(history, hashes)),
            patch.object(Path, "read_bytes", new=lambda p: vault[p]),
        ):
            batches, tapes, _, params = driver.inventory()
            self.assertEqual(len(batches), 1)
            self.assertEqual(len(tapes), params["encodings"])
            self.assertEqual(params["labels"], 7)
            vault[driver.RAW / "generation/job-0000.json"] += b" "
            with self.assertRaises(ValueError):
                driver.inventory()

    def test_all_offset_disagreements_remain_in_the_report(self):
        parents, hashes = fixture()
        labels = audit.successful(parents)
        saved = ledger(labels, hashes, encodings(labels))
        first = saved["jobs"][0]
        first["gjs"]["answers"][0:3] = [False, True, True]
        first["browser"]["answers"][1] = True
        out = audit.verify_responses(saved, labels, hashes)
        self.assertEqual(out["responses"], dict(gjs=[3, 1, 1], browser=[4, 1, 0]))
        self.assertEqual(
            [(v["backend"], v["offset"]) for v in out["mismatches"]],
            [("gjs", 0), ("gjs", -1), ("gjs", 1), ("browser", -1)],
        )
        self.assertEqual({v["id"] for v in out["mismatches"]}, {first["ids"][0]})

    def test_unexpected_reply_shape_or_changed_inventory(self):
        data, hashes = fixture()
        labels = audit.successful(data)
        saved = ledger(labels, hashes, encodings(labels))
        mutations = (
            lambda e: e["gjs"]["answers"].pop(),
            lambda e: e["browser"]["answers"].__setitem__(0, 1),
            lambda e: e["gjs"].update(version=1),
            lambda e: e["browser"].update(restricted=False),
            lambda e: e["browser"].update(ready=False),
            lambda e: e["browser"]["assets"].append("extra"),
            lambda e: e["encodings"][0]["labels"].pop(),
            lambda e: e["encodings"][0].update(encoding_sha256=digest("changed")),
            lambda e: e["encodings"][0].update(frame=1),
            lambda e: e["encodings"].reverse(),
            lambda e: e["ids"].reverse(),
            lambda e: e.update(status="pending"),
        )
        for i, edit in enumerate(mutations):
            changed = deepcopy(saved)
            edit(changed["jobs"][0])
            with self.subTest(mutation=i), self.assertRaises((ValueError, TypeError)):
                audit.verify_responses(changed, labels, hashes)
        with self.assertRaises(ValueError):
            audit.verify_responses(saved, labels, dict(hashes, play=digest("wrong parent")))

    def test_private_source_projection_and_deduplication(self):
        data, _ = fixture()
        labels = audit.successful(data)
        by_label, tapes = {}, {}
        for phase, ledger_data in data.items():
            for i, entry in enumerate(ledger_data["jobs"]):
                if phase == "qualification":
                    local = deepcopy(entry["qualification"])
                    items = local["full"]
                else:
                    local = deepcopy({k: entry[k] for k in ("row", "verification")})
                    items = [local]
                for (label, _), item in zip(audit.slots(phase, i, entry), items, strict=True):
                    if label in labels:
                        item["row"]["recording"] = "variant" if label == "play/1" else item["row"]["input_sha256"]
                driver.recover_tapes(phase, i, entry, local, labels, by_label, tapes)
        self.assertEqual(by_label, encodings(labels))
        self.assertEqual(len(tapes), 4)
        batch = next(iter(audit.batches(labels, by_label).values()))
        requests = driver.requests(batch, tapes)
        self.assertEqual([e["target"] for e in requests], [i["frame"] + delta for i in batch for delta in (0, -1, 1)])
        tapes[batch[0]["encoding_sha256"]] = "altered"
        with self.assertRaises(ValueError):
            driver.requests(batch, tapes)

    def test_reject_private_extras_and_missing_recordings(self):
        data, _ = fixture()
        labels = audit.successful(data)
        for i in (0, 2):
            entry = data["generation"]["jobs"][i]
            local = deepcopy({k: entry[k] for k in ("row", "verification")})
            if i == 2:
                local["row"]["recording"] = "unexpected"
            with self.assertRaises(ValueError):
                driver.recover_tapes("generation", i, entry, local, labels, {}, {})
        with self.assertRaises(ValueError):
            audit.public_object([("recording", "unexpected")])

    def test_one_layout_per_batch_and_stable_order(self):
        labels = {f"play/{t}/{i}": (t, 100 + i, digest(i)) for t, i in product(audit.TRACKS[:2], range(9))}
        variants = encodings(labels)
        batches = audit.batches(labels, variants)
        self.assertEqual([len(x) for x in batches.values()], [8, 1, 8, 1])
        self.assertEqual(batches, audit.batches(dict(reversed(list(labels.items()))), variants))
        ids = list(variants)
        variants[ids[1]] = variants[ids[0]]
        with self.assertRaises(ValueError):
            audit.batches(labels, variants)

    def test_both_local_commands_use_the_same_private_pipe(self):
        payload = [dict(target=f, recording="fixture_only") for f in (9000, 8999, 9001)]
        fake = answers(1)
        gjs = SimpleNamespace(stderr="", stdout=json.dumps(dict(gjs=audit.GJS, values=fake["gjs"]["answers"])))
        browser = SimpleNamespace(stdout=json.dumps(fake["browser"]))
        with (
            patch.object(driver.subprocess, "run", side_effect=[gjs, browser]) as calls,
            patch.object(driver.time, "monotonic", side_effect=[2.0, 2.01]),
        ):
            answer = driver.run_batch(audit.TRACKS[0], payload, "dummy", Path("fixture"))
        self.assertEqual(answer, fake)
        self.assertEqual(calls.call_count, 2)
        for call in calls.call_args_list:
            args = call.args[0]
            self.assertNotIn("fixture_only", str(args))
            self.assertEqual(json.loads(call.kwargs["input"]), payload)
            self.assertTrue(call.kwargs["capture_output"] and call.kwargs["check"])
            self.assertEqual(call.kwargs["timeout"], 300)
            self.assertGreaterEqual(int(args[2]), 8)

    def test_maximum_batch_and_request_inventory(self):
        labels = {f"play/{t}/{i}": (t, 10000 + i, digest(i)) for t, i in product(audit.TRACKS, range(112))}
        hashes = {"play": digest("max")}
        record = ledger(labels, hashes, encodings(labels))
        report = audit.verify_responses(record, labels, hashes)
        self.assertEqual((report["encodings"], report["batches"], report["requests_per_runtime"]), (1568, 196, 4704))


if __name__ == "__main__":
    unittest.main()
