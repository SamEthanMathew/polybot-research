"""Ledger tests with invented laps, hashes and outcomes. No simulator or fast-study results."""

import hashlib
import json
import unittest
from copy import deepcopy
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools import acg_fast_audit as audit

FIRST = ("desert-1", 0)
T, _, CROSSINGS = audit.REFERENCES[FIRST[0]]
ARMS = ("standard", "once")


def digest(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n"
    return hashlib.sha256(data.encode()).hexdigest()


def ledger(name, jobs, reserve, **inputs):
    params = dict(plan_sha256=audit.PLAN, max_workers=8, cap=27_000_000, total_reserve=reserve, **inputs)
    return dict(study="fast/" + name, completed=True, manifest_sha256=digest(name), parameters=params, jobs=jobs)


def job(key, **items):
    return dict(job=list(key), status="completed", wall_ms=2, **items)


def checked(row):
    t, _, times = audit.REFERENCES[row["track"]]
    f = row["finish_ms"]
    fresh = None
    if f is not None:
        fresh = dict(
            cpu_us=11,
            wall_ms=1,
            fresh_process_verified=True,
            verifier_calls=1,
            candidate_crossings=list(times),
            reference_crossings=list(times),
            strict_violations=[],
            verification_replay_ticks=t + 2 * f,
        )
    return dict(
        row=row,
        verification=fresh,
        acquisition_verifier_calls=int(f is not None),
        acquisition_verification_replay_ticks=f or 0,
    )


def pool(start, draws, split, once):
    values = [0, int(split), 0, 0, 0]
    return dict(
        s=start, draws=draws, gated=int(split), selected=int(once and split), winners=list(values), choices=list(values)
    )


def make_generation(streams, prior, selected):
    """All artificial laps except the selected pair return the same control sequence."""
    jobs = []
    reserve = 0
    for item in streams:
        t, r, stream = item["track"], item["replicate"], item["generation"]
        base = audit.REFERENCES[t][0]
        split = selected and (t, r) == FIRST
        counts = audit._draw_counts(stream, base + 300)
        for arm in ARMS:
            alternate = split and arm == "once"
            finish = base + int(alternate)
            steps = [pool(d, counts[i + 1], split and not d, alternate) for i, d in enumerate(range(0, finish, 1000))]
            prefix = digest((t, r, "pool"))
            row = dict(
                track=t,
                replicate=r,
                stream=stream,
                arm=arm,
                source_sha256=digest(t),
                base_ms=base,
                finish_ms=finish,
                terminal="finish",
                verified=True,
                input_sha256=digest("B" if alternate else t),
                cap=27_000_000,
                cpu_us=50,
                wall_ms=2,
                first_split=0 if split else None,
                prefix_sha256=prefix,
                path_sha256=digest((t, arm)) if split else prefix,
                decisions=steps,
                draws=steps[-1]["draws"],
                ticks=base + finish + 129 * finish,
            )
            jobs.append(job((t, r, arm), **checked(row)))
            limit = base + 300
            reserve += 2 * base + 4 * limit + 129 * sum(min(limit - d, 4000) for d in range(0, limit, 1000))
    return ledger(
        "generation",
        jobs,
        reserve,
        prior_labels=prior,
        streams=streams,
        retries_sha256=audit.RETRIES,
        references={t: [f, s] for t, (f, s, _) in audit.REFERENCES.items()},
    )


def make_qualification(gen):
    jobs = []
    reserve = 0
    for a, b in zip(gen["jobs"][::2], gen["jobs"][1::2], strict=True):
        std = a["row"]
        t, r = a["job"][:2]
        base = std["base_ms"]
        eligible = std["first_split"] is not None
        full, geometry = [], None
        cut_ticks = 2000 if eligible else 0
        if eligible:
            cut = {
                arm: dict(
                    checkpoint=0,
                    prefix_sha256=digest(("prefix", arm)),
                    position_sha256=digest(("position", arm)),
                    state_sha256=digest(("state", arm)),
                    matches_source=arm == "standard",
                )
                for arm in ARMS
            }
            windows = {
                str(h): dict(
                    standard=digest(("A", h)), source=digest(("A", h)), once=digest(("B", h)), differing_ticks=n
                )
                for h, n in ((3000, 1), (8000, 3))
            }
            geometry = dict(
                cut=cut,
                windows=windows,
                distance_m=5,
                heading_deg=12,
                source_prefix_sha256=cut["standard"]["prefix_sha256"],
                prefix_differing_ticks=5,
            )
            for receiver, donor in product(ARMS, repeat=2):
                original = (a if receiver == ARMS[0] else b)["row"]
                win = receiver == donor
                finish = original["finish_ms"] if win else None
                full.append(
                    checked(
                        dict(
                            track=t,
                            replicate=r,
                            receiver=receiver,
                            donor=donor,
                            b=1000,
                            base_ms=base,
                            finish_ms=finish,
                            terminal="finish" if win else "limit",
                            end_frame=finish or base + 2000,
                            input_sha256=original["input_sha256"] if win else None,
                            verified=True if win else None,
                            first_difference_ms=None if win else 2000,
                            lock_sha256=digest(("suffix", donor)),
                        )
                    )
                )
        q = dict(
            track=t,
            replicate=r,
            b=1000 if eligible else None,
            base_ms=base,
            stream=std["stream"],
            eligible=eligible,
            exclusion_reasons=[] if eligible else ["no_disagreement"],
            geometry=geometry,
            full=full,
            cut_ticks=cut_ticks,
            ticks=cut_ticks + sum(e["row"]["end_frame"] for e in full),
            cpu_us=10,
            wall_ms=1,
        )
        jobs.append(job((t, r), qualification=q))
        reserve += 22 * base + 32600
    return ledger("qualification", jobs, reserve, generation_sha256=digest(gen))


def make_probe(receiver, stream, order="OB"):
    # Standard has exactly the source bytes. A scores better as borrower, so B supplies the ending.
    letter = "A" if receiver == "standard" else "B"
    other = "B" if letter == "A" else "A"
    sequence = "".join(letter if relative == "O" else other for relative in order)
    history = (receiver, sequence)
    handoff = dict(
        frame=9000,
        checkpoint=0,
        early=False,
        finished_during_playback=False,
        input_sha256=digest(history),
        state_sha256=digest(("state", history)),
        position_sha256=digest(("pos", history)),
        heading_deg=1,
    )
    distance = 1 if receiver == "standard" else 2

    def score(duration):
        return dict(
            duration=duration,
            matched_tick=9000,
            checkpoint=0,
            same_checkpoint=True,
            lag=0,
            distance_m=distance,
            heading_deg=2,
            signed_deficit_mps=-1,
            value=100 * distance + 10,
            estimate=duration + 100 * distance + 10,
        )

    choice = dict(
        scores=dict(source=score(T), standard=score(T), once=score(T + 1)),
        by_score=dict(guide="source", ties=2),
        by_time=dict(guide="source", ties=2),
    )
    refs = 3 * T + 1
    return dict(
        track=FIRST[0],
        replicate=0,
        receiver=receiver,
        stream=stream,
        b=1000,
        base_ms=T,
        cap=27_000_000,
        handoff=handoff,
        choice=choice,
        order=order,
        ticks=refs + 9000,
        reference_ticks=refs,
    )


def make_play(probe, geometry):
    row = deepcopy(probe)
    arm, order = row["receiver"], row["order"]
    partner = ARMS[1 - ARMS.index(arm)]
    suppliers = [arm if c == "O" else partner for c in order]
    halves = {a: [digest((a, i)) for i in (0, 1)] for a in ARMS}
    halves["source"] = list(halves["standard"])
    windows = {g: geometry["windows"]["8000"][g] for g in halves}
    lock = windows[suppliers[0]] if suppliers[0] == suppliers[1] else digest(("planned", suppliers))
    counts = audit._draw_counts(row["stream"], T + 300)
    success = order == "OO" or (arm == "standard" and order == "OB")
    finish = T if success else None
    decisions = [
        dict(
            a=d,
            index=0 if success else -1,
            steps=129 * min(T + 300 - d, 4000) + min(1000, T - d),
            draws=counts[d // 1000 + 1],
        )
        for d in range(9000, T if success else 9001, 1000)
    ]
    if not success:
        decisions[0]["steps"] = 129 * 3683
    changes = (order[0] == "B") + 2 * (order[1] == "B")
    row.update(
        h=8000,
        mode={"OO": "own", "BB": "exchange"}.get(order, "mixed"),
        guide="source",
        guide_ms=T,
        guide_sha256=digest(FIRST[0]),
        limit_ms=T + 300,
        checkpoint_limits=[t + 2000 for t in CROSSINGS],
        guide_window_covers_final=True,
        donor=arm if order == "OO" else partner,
        block_donors=suppliers,
        block_sha256=[halves[s][i] for i, s in enumerate(suppliers)],
        source_blocks_sha256=halves,
        windows_sha256=windows,
        between_tape_changes=[1, 2],
        lock_sha256=lock,
        prefix_sha256=geometry["cut"][arm]["prefix_sha256"],
        lock_matches_guide=lock == windows["source"],
        prefix_through_handoff_matches_guide=(arm == "standard" and order == "OO"),
        pure_history_sha256=dict(standard=digest((arm, "AA")), once=digest((arm, "BB"))),
        planned_borrowed_ticks=4000 * order.count("B"),
        actual_borrowed_ticks=4000 * order.count("B"),
        played_block_ticks=[4000, 4000],
        planned_changed_ticks=changes,
        actual_changed_ticks=changes,
        draws=counts[9],
        path=decisions,
        ticks=row["ticks"] + sum(p["steps"] for p in decisions),
        end_frame=finish or 9000,
        finish_ms=finish,
        terminal="finish" if success else "no_candidate",
        verified=True if success else None,
        input_sha256=digest(("finish", arm, order)) if success else None,
        cpu_us=100,
        wall_ms=3,
    )
    return checked(row)


def decision_digest(doc):
    return hashlib.sha256((json.dumps(doc, sort_keys=True, indent=2) + "\n").encode()).hexdigest()


def later_stages(gen, qualification):
    recovery = gen["parameters"]["streams"][0]["recovery"]
    links = dict(generation_sha256=digest(gen), qualification_sha256=digest(qualification))
    refs = 3 * T + 1
    probes = ledger("probes", [job((*FIRST, a), row=make_probe(a, recovery)) for a in ARMS], 2 * (refs + 9000), **links)
    links["probes_sha256"] = digest(probes)
    decisions = dict(
        plan_sha256=audit.PLAN,
        program_sha256=digest("sealed program"),
        **links,
        choices=[dict(pair=list(FIRST), fast="A", probe="B", tie=False)],
    )
    links["decisions_sha256"] = decision_digest(decisions)
    geometry = qualification["jobs"][0]["qualification"]["geometry"]
    trials = [
        job((*FIRST, a, o), **make_play(make_probe(a, recovery, o), geometry))
        for a in ARMS
        for o in ("OO", "OB", "BO", "BB")
    ]
    limit = T + 300
    cost = 129 * sum(min(limit - d, 4000) for d in range(9000, limit, 1000))
    reserve = 8 * (refs + limit + cost + T + 3 * limit)
    return probes, decisions, ledger("play", trials, reserve, **links)


def synthetic_labels():
    # Block exactly three generation labels and two recovery labels. The third
    # recovery candidate is precisely 100,000 draws away and should be admitted.
    stride = 0x6D2B79F5
    labels = [n * stride % 2**32 for n in range(2326)]
    labels.extend((882011000, 882011001, 882011002))
    labels.extend((883024000 + i + stride * gap) % 2**32 for i, gap in enumerate((-99999, 99999, 100000)))
    return sorted(labels)


class Acquisition(unittest.TestCase):
    def test_stream_positions_and_skipped_draws(self):
        prior = synthetic_labels()
        with self.assertRaises(ValueError):
            audit._streams(prior)  # The production digest must reject an invented history.
        with patch.object(audit, "PRIOR", digest(prior)):
            rows = audit._streams(prior)
        self.assertEqual(len(prior), 2332)
        self.assertEqual(len(rows), 112)
        self.assertEqual(digest(rows), "185084c776463a208833a1994295ae0f37e8d9a3d4ab6ad7d65a5007c585993b")
        self.assertEqual((rows[11]["generation"], rows[24]["recovery"]), (882011003, 883024002))
        self.assertEqual(audit._draw_counts(882000000, T + 300)[:4], (0, 1142, 2234, 3446))
        self.assertEqual(audit._draw_counts(883000000, T + 300)[9], 10218)
        with self.assertRaises(ValueError):
            audit._streams(prior[1:])
        blocked = list(range(882000000, 882002332))
        with patch.object(audit, "PRIOR", digest(blocked)), self.assertRaisesRegex(ValueError, "range exhausted"):
            audit._streams(blocked)

    def test_complete_schedule_and_absence_of_eligible_pairs(self):
        prior = synthetic_labels()
        self.enterContext(patch.object(audit, "PRIOR", digest(prior)))
        gen = make_generation(audit._streams(prior), prior, selected=False)
        q = make_qualification(gen)
        self.assertEqual(gen["parameters"]["total_reserve"], 3_008_133_888)
        self.assertEqual(q["parameters"]["total_reserve"], 69_958_144)
        with TemporaryDirectory() as folder:
            for stage, doc in (("generation", gen), ("qualification", q)):
                path = Path(folder, stage)
                path.mkdir()
                (path / "results.json").write_bytes(audit._bytes(doc))
            report = audit.verify(folder)
            self.assertEqual(report["stats"]["generation_finishes"], 224)
            self.assertEqual(report["stats"]["no_disagreement"], 112)
            self.assertEqual(report["stats"]["eligible_pairs"], 0)
            self.assertEqual(report["totals"], {})


class SmallLedgers(unittest.TestCase):
    """Use the first scheduled pair to make each single-field corruption inexpensive."""

    @classmethod
    def setUpClass(cls):
        cls.prior = synthetic_labels()
        cls.enterClassContext(patch.object(audit, "PRIOR", digest(cls.prior)))
        cls.streams = audit._streams(cls.prior)[:1]

    def setUp(self):
        self.enterContext(patch.object(audit, "PAIRS", (FIRST,)))
        self.gen = make_generation(self.streams, self.prior, selected=True)
        self.q = make_qualification(self.gen)

    def test_original_qualification_without_a_proximity_filter(self):
        stats = audit.qualification(self.q, self.gen)["stats"]
        self.assertEqual(stats["eligible_pairs"], 1)
        self.assertEqual((stats["whole_own"], stats["whole_exchange"]), (2, 0))
        self.assertEqual(audit.generation(self.gen)["stats"]["generation_finishes"], 2)

    def test_generation_corruptions(self):
        cases = [
            (("completed",), 1),
            (("manifest_sha256",), "bad"),
            (("parameters", "plan_sha256"), digest("different plan")),
            (("parameters", "streams", 0, "generation"), 882000001),
            (("parameters", "references", "desert-1", 0), T + 1),
            (("jobs", 0, "row", "decisions", 0, "draws"), 1143),
            (("jobs", 1, "row", "decisions", 0, "selected"), 0),
            (("jobs", 1, "row", "decisions", 1, "gated"), False),
            (("jobs", 1, "row", "decisions", 0, "choices", 1), 0),
            (("jobs", 1, "row", "decisions", 0, "gated"), 2),
            (("jobs", 1, "row", "first_split"), None),
            (("jobs", 1, "row", "ticks"), T),
            (("jobs", 0, "row", "recording"), "forbidden"),
            (("jobs", 1, "verification", "reference_crossings", 0), 10683),
            (("jobs", 1, "verification", "candidate_crossings", 0), 12683),
            (("jobs", 1, "verification", "verification_replay_ticks"), T),
            (("jobs", 1, "acquisition_verifier_calls"), True),
        ]
        for path, value in cases:
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    audit.generation(changed(self.gen, path, value))
        for jobs in (self.gen["jobs"][:1], self.gen["jobs"][::-1], self.gen["jobs"][:1] * 2):
            with self.assertRaises(ValueError):
                audit.generation(dict(self.gen, jobs=jobs))

    def test_qualification_corruptions(self):
        cases = [
            (("b",), 2000),
            (("eligible",), False),
            (("ticks",), 0),
            (("geometry", "heading_deg"), float("nan")),
            (("geometry", "cut", "standard", "checkpoint"), 1),
            (("geometry", "windows", "3000", "differing_ticks"), 4),
            (("full", 1, "row", "first_difference_ms"), 3000),
            (("full", 2, "row", "lock_sha256"), digest("changed")),
            (("full", 0, "row", "input_sha256"), digest("other")),
        ]
        for path, value in cases:
            with self.subTest(path=path), self.assertRaises(ValueError):
                audit.qualification(changed(self.q, ("jobs", 0, "qualification", *path), value), self.gen)
        with self.assertRaises(ValueError):
            audit.qualification(self.q, changed(self.gen, ("jobs", 1, "wall_ms"), 5))

    def test_eligibility_boundaries_and_multiple_reasons(self):
        arms = dict(zip(ARMS, self.gen["jobs"], strict=True))
        arms["standard"]["row"]["finish_ms"] = None
        arms["once"]["verification"]["strict_violations"].append({})
        self.assertEqual(
            audit._exclusions(arms, T + 1 - 8000),
            ["standard_no_finish", "once_late_crossing", "once_insufficient_tape"],
        )
        self.assertEqual(audit._exclusions(arms, None), ["standard_no_finish", "once_late_crossing", "no_disagreement"])

    def test_strict_crossing_excludes_but_keeps_the_verified_finish(self):
        fresh = self.gen["jobs"][1]["verification"]
        late = CROSSINGS[0] + 2001
        fresh["candidate_crossings"][0] = late
        fresh["strict_violations"] = [dict(checkpoint=0, frame=late, limit=late - 1)]
        self.q["parameters"]["generation_sha256"] = digest(self.gen)
        qualification = self.q["jobs"][0]["qualification"]
        qualification.update(
            eligible=False, exclusion_reasons=["once_late_crossing"], geometry=None, full=[], cut_ticks=0, ticks=0
        )
        counts = audit.qualification(self.q, self.gen)["stats"]
        self.assertEqual(counts["generation_finishes"], 2)
        self.assertEqual(counts["generation_late_finishes"], 1)
        self.assertEqual(counts["eligible_pairs"], 0)
        qualification["exclusion_reasons"].append("standard_no_finish")
        with self.assertRaises(ValueError):
            audit.qualification(self.q, self.gen)

    def test_no_candidate_and_limit_are_distinct(self):
        entry = self.gen["jobs"][1]
        row = entry["row"]
        row.update(verified=None, input_sha256=None, finish_ms=None, terminal="limit")
        entry.update(checked(row))
        self.assertEqual(audit.generation(self.gen)["stats"]["generation_finishes"], 1)
        row["terminal"] = "no_candidate"
        with self.assertRaises(ValueError):
            audit.generation(self.gen)
        row["decisions"] = row["decisions"][:10]
        row["decisions"][-1].update(choices=[-1] * 5, winners=[-1] * 5, gated=0, selected=-1)
        row.update(draws=row["decisions"][-1]["draws"], ticks=1_000_000)
        self.assertEqual(audit.generation(self.gen)["stats"]["generation_finishes"], 1)

    def test_complete_stages_and_policy_totals(self):
        probes, decisions, trials = later_stages(self.gen, self.q)
        self.assertEqual(audit.probes(probes, self.gen, self.q)["work"]["probes_playback"], 18000)
        report = audit.play(trials, self.gen, self.q, probes, decisions)
        self.assertEqual(
            report["totals"],
            dict(
                n=2,
                pairs=1,
                own=2,
                early=0,
                late=1,
                exchange=0,
                free=2,
                both=1,
                first=1,
                last=2,
                low=1,
                high=2,
                fast=1,
                probe=2,
                a_last=1,
                b_last=2,
            ),
        )
        self.assertEqual(report["coin"], dict(coefficients=[0, 1, 1], denominator=2))
        self.assertEqual(report["comparisons"]["probe_fast"]["tracks_pp"], 50)
        self.assertEqual(report["by_track"]["summer-5"], dict(n=0, pairs=0))
        work = report["work"]
        parts = ("references", "playback", "commits", "rollouts")
        self.assertEqual(work["play"], sum(work["play_" + k] for k in parts))
        self.assertEqual(work["probe_charged"], work["own_charged"] + work["probes"])
        self.assertEqual(report["stats"]["fast_loss_vs_own"], 1)
        self.assertEqual(report["stats"]["probe_loss_vs_own"], 0)
        # The sealed decision record uses a different JSON representation from the job ledgers.
        with TemporaryDirectory() as folder:
            stages = (("generation", self.gen), ("qualification", self.q), ("probes", probes), ("play", trials))
            for name, doc in stages:
                path = Path(folder, name)
                path.mkdir()
                (path / "results.json").write_bytes(audit._bytes(doc))
            with self.assertRaises(ValueError):
                audit.verify(folder)
            target = Path(folder, "decisions.json")
            target.write_text(json.dumps(decisions, indent=2, sort_keys=True) + "\n")
            self.assertEqual(audit.verify(folder), report)
            target.write_text(target.read_text().replace("{", '{"choices": [], ', 1))
            with self.assertRaises(ValueError):
                audit.verify(folder)

    def test_ledger_chain_and_presearch_choice(self):
        probes, decisions, trials = later_stages(self.gen, self.q)
        for key, value in (("probe", "A"), ("fast", "B"), ("tie", True), ("pair", ["desert-1", 2])):
            wrong = changed(decisions, ("choices", 0, key), value)
            sealed = changed(trials, ("parameters", "decisions_sha256"), decision_digest(wrong))
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit.play(sealed, self.gen, self.q, probes, wrong)
        for name in ("generation", "qualification", "probes", "decisions"):
            broken = changed(trials, ("parameters", name + "_sha256"), digest("other"))
            with self.subTest(stage=name), self.assertRaises(ValueError):
                audit.play(broken, self.gen, self.q, probes, decisions)
        for path, value in [
            (("ticks",), 9000),
            (("order",), "BO"),
            (("stream",), 882000000),
            (("draws",), 0),
            (("choice", "scores", "once", "value"), 0),
            (("choice", "by_time", "ties"), 1),
            (("choice", "scores", "source", "heading_deg"), float("inf")),
            (("handoff", "checkpoint"), 5),
            (("handoff", "frame"), 8999),
        ]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                audit.probes(changed(probes, ("jobs", 0, "row", *path), value), self.gen, self.q)

    def test_play_corruptions(self):
        probes, decisions, trials = later_stages(self.gen, self.q)
        for i, path, value in [
            (0, ("prefix_through_handoff_matches_guide",), False),
            (1, ("handoff", "state_sha256"), digest("changed OB state")),
            (1, ("handoff", "heading_deg"), 5),
            (1, ("choice", "scores", "once", "signed_deficit_mps"), -10),
            (2, ("guide",), "once"),
            (2, ("reference_ticks",), T),
            (2, ("guide_sha256",), digest("other")),
            (2, ("path", 0, "draws"), 3),
            (2, ("path", 0, "steps"), 0),
            (2, ("draws",), 0),
            (2, ("path", 0, "a"), 8000),
            (2, ("path", 0, "index"), 42),
            (2, ("end_frame",), 9001),
            (3, ("actual_changed_ticks",), 0),
            (3, ("planned_borrowed_ticks",), 4000),
            (3, ("checkpoint_limits", 0), 12683),
            (3, ("path",), []),
            (4, ("block_donors", 1), "standard"),
            (4, ("donor",), "standard"),
            (5, ("block_sha256", 1), digest("other")),
            (5, ("lock_sha256",), digest("other")),
            (5, ("pure_history_sha256", "once"), digest("other")),
            (6, ("between_tape_changes",), [2, 1]),
            (7, ("played_block_ticks",), [4000, 3999]),
            (7, ("source_blocks_sha256", "once", 0), digest("other")),
        ]:
            with self.subTest(i=i, path=path), self.assertRaises(ValueError):
                bad = changed(trials, ("jobs", i, "row", *path), value)
                audit.play(bad, self.gen, self.q, probes, decisions)
        with self.assertRaises(ValueError):
            audit.play(dict(trials, jobs=trials["jobs"][:-1]), self.gen, self.q, probes, decisions)

    def test_repeated_playbacks_require_exact_in_pair_and_record_between_pair_digests(self):
        state = audit._Audit()
        state.generation(self.gen)
        state.qualification(self.q)
        old = make_probe("standard", self.streams[0]["recovery"], "OO")
        state._handoff((*FIRST, "standard", "OO"), old)
        duplicate = dict(old, order="BO")
        state._handoff((*FIRST, "standard", "BO"), duplicate)
        changed_digest = digest("different raw bytes")
        with self.assertRaisesRegex(ValueError, "pair playback"):
            state._handoff((*FIRST, "standard", "BO"), changed(duplicate, ("handoff", "state_sha256"), changed_digest))

        second = FIRST[0], 1
        state.eligible[second] = state.eligible[FIRST]
        state.generated[second] = deepcopy(state.generated[FIRST])
        state.streams[second] = dict(recovery=883001000)
        # A different partner trace can change its own descriptive score.
        state.generated[second]["once"]["row"]["input_sha256"] = digest("another partner")
        new = dict(deepcopy(old), replicate=1, stream=883001000)
        new["handoff"]["state_sha256"] = changed_digest
        new["choice"]["scores"]["once"]["signed_deficit_mps"] = -2
        state._handoff((*second, "standard", "OO"), new)
        evidence = audit._playback_summary(
            {FIRST: {("standard", "OO"): old, ("standard", "BO"): duplicate}, second: {("standard", "OO"): new}}
        )
        self.assertEqual(evidence["counts"]["within_pair_play_comparisons"], 1)
        self.assertEqual(evidence["counts"]["cross_replicate_play_comparisons"], 2)
        self.assertEqual(evidence["counts"]["raw_state_differing_comparisons"], 2)
        self.assertEqual(evidence["counts"]["raw_state_differing_histories"], 1)
        observations = evidence["repeated"][0]["observations"]
        self.assertEqual(len(observations), 3)
        self.assertEqual(observations[-1], dict(job=[*second, "standard", "OO"], state_sha256=changed_digest))

    def test_cross_replicate_exposed_fields_and_common_guide_scores_are_mandatory(self):
        old = make_probe("standard", self.streams[0]["recovery"], "OO")
        second = FIRST[0], 1
        for field in ("position_sha256", "heading_deg", "score"):
            state = audit._Audit()
            state.generation(self.gen)
            state.qualification(self.q)
            state._handoff((*FIRST, "standard", "OO"), old)
            state.eligible[second] = state.eligible[FIRST]
            state.generated[second] = state.generated[FIRST]
            state.streams[second] = dict(recovery=883001000)
            new = dict(deepcopy(old), replicate=1, stream=883001000)
            new["handoff"]["state_sha256"] = digest("different raw bytes")
            if field == "score":
                # A negative deficit does not change J. All measured terms must still agree.
                for name in ("standard", "source"):
                    new["choice"]["scores"][name]["signed_deficit_mps"] = -2
            else:
                new["handoff"][field] = digest("different position") if field == "position_sha256" else 1.5
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "playback fields|guide score"):
                state._handoff((*second, "standard", "OO"), new)


class Arithmetic(unittest.TestCase):
    def test_all_binary_outcome_tables(self):
        # The two rows below are explicitly in the order AA AB BA BB for each opening.
        for bits in product((0, 1), repeat=8):
            a, b = bits[:4], bits[4:]
            wins = dict(zip(product(ARMS, ("OO", "OB", "BO", "BB")), (*a, *reversed(b)), strict=True))
            result = audit._pair_counts(wins, dict(fast="B", probe="A"))
            self.assertEqual(result["free"], max(a) + max(b))
            self.assertEqual(result["both"], max(a[j] + b[j] for j in range(4)))
            self.assertEqual(result["first"], max(max(a[:2]) + max(b[:2]), max(a[2:]) + max(b[2:])))
            self.assertEqual(result["last"], max(max(a[::2]) + max(b[::2]), max(a[1::2]) + max(b[1::2])))
            self.assertEqual(result["probe"], a[0] + b[2])
            self.assertEqual(result["fast"], a[1] + b[3])
            self.assertEqual(result["late"], a[1] + b[2])
            self.assertEqual(result["early"], a[2] + b[1])

    def test_playback_rank_and_faster_ties(self):
        def rank(frame, *, early=False, finish=False, score=1):
            return audit._rank(
                dict(
                    handoff=dict(frame=frame, early=early, finished_during_playback=finish),
                    choice=None if early or finish else dict(scores=dict(source=dict(value=score))),
                )
            )

        earlier = rank(7000, finish=True)
        later = rank(8000, finish=True)
        failure = rank(7500, early=True)
        alive = rank(9000, score=-1.25)
        self.assertLess(earlier, later)
        self.assertLess(later, alive)
        self.assertLess(alive, failure)
        self.assertLess(alive, rank(9000, score=-1.249999999))
        self.assertEqual(audit._decision(FIRST, (10, 10), (failure, earlier))["probe"], "A")
        self.assertEqual(audit._decision(FIRST, (10, 10), (earlier, later))["probe"], "B")
        for times, answer in (((10, 10), "A"), ((10, 9), "B")):
            d = audit._decision(FIRST, times, (failure, rank(7300, early=True)))
            self.assertEqual((d["probe"], d["fast"], d["tie"]), (answer, answer, True))

    def test_shortened_blocks(self):
        changes = (5, 2999, 3000, 3998, 4000, 4001, 7999)
        for end in (0, 5, 6, 1000, 3000, 3500, 4000, 4001, 7000, 7999, 8000):
            lo, hi = audit._difference_bounds(2, [4, 3], 5, end)
            self.assertTrue(lo <= sum(t < end for t in changes) <= hi)
            if end in (0, 5, 6, 3000, 4000, 8000):
                self.assertEqual(lo, hi)
        with self.assertRaises(ValueError):
            audit._difference_bounds(2, [4, 3], 2999, 3500)

    def test_early_playback_still_consumes_scheduled_draws(self):
        # Summer 1. A late borrower crossed no checkpoint by the first forbidden tick.
        pair = ("summer-1", 0)
        key = (*pair, "standard", "OB")
        base, _, crossings = audit.REFERENCES[pair[0]]
        first_forbidden = crossings[0] + 2001
        check = audit._Audit()
        check.eligible[pair] = dict(b=1000, geometry=dict(cut=dict(standard=dict(checkpoint=0))))
        check.generated[pair] = {
            a: dict(row=dict(finish_ms=base), verification=dict(candidate_crossings=[6000, *crossings[1:]]))
            for a in ARMS
        }
        stream = 883032000
        check.streams = {pair: dict(recovery=stream)}
        hand = dict(
            frame=first_forbidden,
            checkpoint=0,
            early=True,
            finished_during_playback=False,
            input_sha256=digest("history"),
            state_sha256=digest("state"),
            position_sha256=digest("position"),
            heading_deg=-10,
        )
        row = dict(
            track=pair[0],
            replicate=0,
            receiver="standard",
            order="OB",
            stream=stream,
            b=1000,
            base_ms=base,
            limit_ms=base + 300,
            cap=27_000_000,
            reference_ticks=3 * base,
            handoff=hand,
            choice=None,
            path=[],
            terminal="deadline",
            end_frame=first_forbidden,
            ticks=3 * base + first_forbidden,
            draws=audit._draw_counts(stream, base + 300)[9],
        )
        self.assertEqual(check._handoff(key, row), first_forbidden)
        audit._search_path(row, key)
        with self.assertRaises(ValueError):
            audit._search_path(dict(row, draws=0), key)
        with self.assertRaises(ValueError):
            check._handoff(key, changed(row, ("handoff", "frame"), first_forbidden + 1))
        hand.update(
            frame=8500,
            checkpoint=len(crossings),
            finished_during_playback=True,
            early=False,
            input_sha256=digest("finish"),
        )
        row.update(
            input_sha256=hand["input_sha256"], end_frame=8500, finish_ms=8500, terminal="finish", ticks=3 * base + 8500
        )
        check._handoff(key, row)
        audit._search_path(row, key)
        with self.assertRaises(ValueError):
            audit._search_path(dict(row, input_sha256=digest("changed finish")), key)

    def test_group_weights_and_coin_convolution(self):
        selected, outcomes = {}, {}
        for i, track in enumerate(("desert-1", "desert-1", "desert-1", "summer-1")):
            pair = track, i
            prefix = "repeated" if i < 2 else "other"
            selected[pair] = dict(b=1000, geometry=dict(cut=dict(standard=dict(prefix_sha256=prefix))))
            outcomes[pair] = dict(
                n=2,
                free=2,
                both=1,
                first=1,
                last=1 if i == 2 else 2,
                a_last=0,
                b_last=1,
                fast=1,
                probe=0 if i < 2 else 1,
            )
        report = audit._comparisons(outcomes, selected)
        diff = report["comparisons"]["last_first"]
        self.assertEqual(report["context"]["prefixes"], 3)
        self.assertEqual(diff["pairs_pp"], 37.5)
        self.assertAlmostEqual(diff["prefixes_pp"], 100 / 3)
        self.assertAlmostEqual(diff["tracks_pp"], 125 / 3)
        self.assertEqual(report["comparisons"]["probe_fast"]["losses"], 2)
        self.assertEqual(report["coin"], dict(coefficients=[1, 4, 6, 4, 1, 0, 0, 0, 0], denominator=16))


def changed(obj, path, value):
    copy = deepcopy(obj)
    target = copy
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return copy


if __name__ == "__main__":
    unittest.main()
