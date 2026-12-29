"""Synthetic immediate controls only. No study cache, game or acquisition."""

import hashlib
import math
import sys
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_layout_immediate as driver
import acg_layout_immediate_audit as audit

PAIR = ("desert-2", 0)
SEED = 870_000_000
T = 12000
LIMIT = T + 300
B = 1000
COUNTS = audit.layout.pulse_counts(SEED, math.ceil(LIMIT / 1000))


def digest(label):
    return hashlib.sha256(label.encode()).hexdigest()


def toy(receiver="once", terminal="finish"):
    streams = {PAIR: dict(generation=820000000, recovery=SEED)}
    ref = [500, 1400]
    times = {"source": T, "standard": 11950, "once": 11980}
    cuts = {
        a: dict(
            prefix_sha256=digest(a),
            position_sha256=digest(a + " position"),
            state_sha256=digest(a + " qualification"),
            checkpoint=1,
            matches_source=a == "standard",
        )
        for a in driver.gen.ARMS
    }
    q = dict(
        eligible=True, b=B, base_ms=T, geometry=dict(source_prefix_sha256=digest("standard"), heading_deg=0, cut=cuts)
    )
    arms = {}
    for name in driver.gen.ARMS:
        effective = [500 if name == "standard" else 505, 1500]
        row = dict(
            finish_ms=times[name], source_sha256=digest("source"), input_sha256=digest(name + " full"), verified=True
        )
        check = dict(
            fresh_process_verified=True, candidate_crossings=effective, reference_crossings=ref, strict_violations=[]
        )
        arms[*PAIR, name] = dict(row=row, verification=check)
    scores = {}
    for g, time in times.items():
        distance = 0 if g == receiver or (receiver == "standard" and g == "source") else 1
        scores[g] = dict(
            duration=time,
            matched_tick=B,
            lag=0,
            checkpoint=1,
            same_checkpoint=True,
            distance_m=distance,
            heading_deg=0,
            signed_deficit_mps=0,
            value=100 * distance,
            estimate=time + 100 * distance,
        )
    choice = dict(scores=scores, by_score=dict(guide=receiver, ties=1), by_time=dict(guide="standard", ties=1))
    prefix = cuts[receiver]["prefix_sha256"]
    handoff = dict(
        frame=B,
        checkpoint=1,
        early=False,
        finished_during_playback=False,
        input_sha256=prefix,
        state_sha256=digest(receiver + " immediate"),
        position_sha256=cuts[receiver]["position_sha256"],
        heading_deg=0,
    )
    success = terminal == "finish"
    finish = 1500 if success else None
    path = [dict(a=B, index=0, draws=COUNTS[2], steps=130 * 500)]
    fresh = None
    if success:
        fresh = dict(
            fresh_process_verified=True,
            candidate_crossings=[500 if receiver == "standard" else 505, 1250],
            reference_crossings=ref,
            strict_violations=[],
            verification_replay_ticks=T + 2 * finish,
            verifier_calls=1,
            cpu_us=100,
            wall_ms=1,
        )
    elif terminal == "no_candidate":
        path = [dict(a=B, index=-1, draws=COUNTS[2], steps=129 * 2401)]
    else:
        path = [
            dict(a=i, index=0, draws=COUNTS[i // 1000 + 1], steps=129 * min(4000, LIMIT - i) + min(1000, LIMIT - i))
            for i in range(B, LIMIT, 1000)
        ]
    key = (*PAIR, receiver, "immediate", 0, "source")
    row = dict(
        **dict(zip(driver.KEYS, key, strict=True)),
        donor=receiver,
        b=B,
        stream=SEED,
        base_ms=T,
        reference_ticks=sum(times.values()),
        guide_ms=T,
        guide_sha256=digest("source"),
        limit_ms=LIMIT,
        guide_window_covers_final=True,
        checkpoint_limits=[t + 2000 for t in ref],
        prefix_sha256=prefix,
        lock_sha256=digest(""),
        handoff=handoff,
        choice=choice,
        lock_matches_guide=True,
        prefix_through_handoff_matches_guide=receiver == "standard",
        draws=COUNTS[1],
        path=path,
        terminal=terminal,
        cap=20_000_000,
        ticks=sum(times.values()) + B + sum(d["steps"] for d in path),
        end_frame=finish or (LIMIT if terminal == "limit" else B),
        cpu_us=200,
        wall_ms=1,
        finish_ms=finish,
        input_sha256=digest(receiver + " edited") if success else None,
        verified=True if success else None,
    )
    if success:
        row["recording"] = "synthetic private input"
    return key, dict(row=row, verification=fresh), arms, streams, {PAIR: q}


def reduced(receiver="once", terminal="finish"):
    args = toy(receiver, terminal)
    key, _, arms, _, pairs = args
    out = dict(job=list(key), status="completed", wall_ms=1, **driver.validate(*args))
    return out, pairs[PAIR], {a: arms[*PAIR, a] for a in driver.gen.ARMS}


def known():
    return {("source", PAIR[0]): (T, digest("source")), PAIR[0]: [500, 1400]}


class ImmediateControl(unittest.TestCase):
    def test_payload_and_schedule(self):
        key, _, arms, streams, pairs = toy()
        self.assertEqual(driver.schedule(pairs), [(*PAIR, a, "immediate", 0, "source") for a in driver.gen.ARMS])
        private = {a: {**arms[*PAIR, a], "other": "never sent"} for a in driver.gen.ARMS}
        task = driver.payload(key, private, streams, pairs)
        self.assertEqual(set(task), set(driver.KEYS) | {"cap", "b", "stream", "pair"})
        self.assertEqual(task["stream"], SEED)
        self.assertEqual(task["pair"], {a: private[a]["row"] for a in driver.gen.ARMS})

    def test_all_endings(self):
        for receiver in driver.gen.ARMS:
            for terminal in ("finish", "no_candidate", "limit"):
                entry, q, arms = reduced(receiver, terminal)
                driver.x.FixedStudy._validate_public(entry)
                work = audit.case(tuple(entry["job"]), entry, q, arms, SEED, COUNTS, known(), Counter())
                self.assertEqual(work["finishes"], int(terminal == "finish"))
                expected = T + 4500 if terminal == "finish" else 0
                self.assertEqual(work["including_replays"], entry["row"]["ticks"] + expected)
                self.assertEqual(work["verifier_calls"], 2 * int(terminal == "finish"))

    def test_private_control_mismatch(self):
        for field, invalid in (
            ("mode", "own"),
            ("h", 3000),
            ("guide", "once"),
            ("lock_sha256", digest("x")),
            ("prefix_sha256", digest("tampered")),
            ("stream", SEED + 1),
            ("ticks", 1000),
        ):
            args = toy()
            args[1]["row"][field] = invalid
            with self.assertRaises(AssertionError):
                driver.validate(*args)
        args = toy()
        args[1]["verification"]["candidate_crossings"][0] += 1
        with self.assertRaises(AssertionError):
            driver.validate(*args)

    def test_reduced_corruption(self):
        entry, q, arms = reduced()
        for path in (
            ("row", "draws"),
            ("row", "path", 0, "draws"),
            ("row", "path", 0, "steps"),
            ("row", "handoff", "frame"),
            ("row", "choice", "scores", "source", "estimate"),
            ("verification", "verification_replay_ticks"),
            ("verification", "candidate_crossings", 0),
            ("acquisition_verifier_calls",),
        ):
            broken = deepcopy(entry)
            node = broken
            for name in path[:-1]:
                node = node[name]
            node[path[-1]] += 1
            with self.assertRaises(ValueError):
                audit.case(tuple(entry["job"]), broken, q, arms, SEED, COUNTS, known(), Counter())

    def test_missing_receiver(self):
        a, q, arms = reduced("standard")
        b, _, _ = reduced("once", "no_candidate")
        driver.audit([a, b])
        data = {"immediate": dict(study="layouts/immediate", jobs=[a, b])}
        selected = {PAIR: (q, arms, SEED)}
        with (
            patch.object(audit, "load", return_value=(data, {})),
            patch.object(audit, "eligibility", return_value=(selected, known())),
        ):
            checked = audit.verify()
            self.assertEqual(checked["immediate_jobs"], 2)
            self.assertEqual(checked["work"]["finishes"], 1)
            data["immediate"]["jobs"].pop()
            with self.assertRaises(ValueError):
                audit.verify()


if __name__ == "__main__":
    unittest.main()
