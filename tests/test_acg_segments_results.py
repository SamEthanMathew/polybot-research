"""Tests for agreement on four blocks. Never use incomplete acquisition data."""

import json
import sys
import unittest
from fractions import Fraction
from itertools import product
from pathlib import Path
from random import Random

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_segments_report as report
import acg_segments_results as study


def cells(a, b):
    return {o: {w: int(w in wins) for w in study.WINDOWS} for o, wins in zip("AB", (a, b), strict=True)}


def profile(a, b, changed=(1, 2, 3, 4), faster="A"):
    return study.evaluate(cells(a, b), changed, faster)


def counted(a, b, group):
    c = profile(a, b)
    for row in c["masks"].values():
        row.update(ticks=0, replay=0, charged=0)
    return dict(**c, prefix=group)


def synthetic():
    """Repeat each already published anchor in memory for the 3 nearby cases.

    The two even blocks are identical across suppliers in this test fixture.
    No search is performed. This construction cannot change a ceiling.
    """
    earlier = study.earlier_jobs()
    pairs = study.sharing.further()
    grouped = {}
    for p, q in pairs.items():
        ch = [q.changes[0], 0, q.changes[1], 0]
        if max(ch) > 2000:
            ch = [v for n in q.changes for v in (n // 2, n - n // 2)]
        grouped[p] = {}
        for arm, o in study.CODE.items():
            grouped[p][o] = {}
            for w in study.WINDOWS:
                original = w[0] * 2 + w[2] * 2
                src = earlier[*p, arm, original]
                grouped[p][o][w] = dict(src, between_tape_changes=ch)
    cases = study.calculate(pairs, grouped)
    _, work = report.measures(cases, grouped)
    counts = study.positions(cases.values())
    checks = dict(
        work["Added"],
        same_window_pairs=0,
        same_stop_only_pairs=0,
        reserve=report.audit.RESERVE,
        late_finishes=0,
        distinct_windows_per_pair={int(k): v for k, v in counts["distinct"].items()},
    )
    return cases, grouped, checks


class Projections(unittest.TestCase):
    def test_full_and_empty(self):
        for a, b in product(((), study.WINDOWS), repeat=2):
            out = profile(a, b)
            for s, m in out["masks"].items():
                self.assertEqual(m["best"], bool(a) + bool(b))
                self.assertEqual(m["two"], (2 ** (8 - len(s))) if a and b else 0)
                self.assertEqual(m["zero"], 0 if a or b else 2 ** (8 - len(s)))
                self.assertEqual(m["witness"], ("AAAA", "AAAA"))
            self.assertEqual(out["minimal"], [""] if a and b else [])
            self.assertEqual(out["mandatory"], "" if a and b else None)
            self.assertEqual(out["distance"], 0 if a and b else None)

    def test_single_witness_all_pairs(self):
        for a, b in product(study.WINDOWS, repeat=2):
            v = profile([a], [b])
            difference = "".join(str(j + 1) for j in range(4) if a[j] != b[j])
            self.assertEqual(v["mandatory"], difference)
            self.assertEqual(v["minimal"], [difference])
            for key, m in v["masks"].items():
                self.assertEqual(m["two"], int(set(key).isdisjoint(difference)))
                self.assertEqual(m["best"], 1 + m["two"])
                if m["best"] == 2:
                    self.assertEqual(m["witness"], (a, b))

    def test_multiple_minimal_not_all_shortest(self):
        v = profile(["AAAA"], ["BAAA", "ABBA", "ABBB"])
        self.assertEqual((v["mandatory"], v["distance"], v["minimal"]), ("", 1, ["1", "23"]))
        w = profile(["BAAA"], ["BAAA"])
        q = study.positions([v, w])
        self.assertEqual((q["no_mandatory_conflict"], q["multiple_minimal"]), (1, 1))
        self.assertEqual(q["shortest"], {"1": 1, "": 1})
        self.assertEqual(q["minimal"], {"1": 1, "23": 1, "": 1})
        u = profile(["AAAA"], ["AABA", "BABB", "BBBA"])
        self.assertEqual(u["mandatory"], "3")

    def test_duplicate_inputs_and_assignment_counts(self):
        for changes in product((0, 2000), repeat=4):
            a = [w for w in study.WINDOWS if all(not n or x == "A" for x, n in zip(w, changes, strict=True))]
            v = profile(a, study.WINDOWS, changes, "B")
            self.assertEqual(v["distinct"], 2 ** sum(c > 0 for c in changes))
            for s, m in v["masks"].items():
                expected = 2 ** sum((2 - int(str(i + 1) in s)) for i, n in enumerate(changes) if n)
                self.assertEqual(m["distinct_choices"], expected)
                self.assertEqual(Fraction(m["distinct_two"], expected), Fraction(m["two"], m["choices"]))
        self.assertRaises(ValueError, profile, ["AAAB"], [], (2, 1, 1, 0))

    def test_policy_bits_and_marginal_invariance(self):
        rnd = Random(43809)
        for _ in range(45):
            bits = {o: {w: rnd.randint(0, 1) for w in study.WINDOWS} for o in "AB"}
            faster = rnd.choice(["A", "B"])
            v = study.evaluate(bits, [5] * 4, faster)
            for s, m in v["masks"].items():
                other = "B" if faster == "A" else "A"
                a = "".join(faster if str(i) in s else other for i in range(1, 5))
                self.assertEqual(m["fast"], bits[faster][faster * 4] + bits[other][a])
                self.assertEqual(
                    Fraction(m["two"] - m["zero"], m["choices"]),
                    Fraction(sum(sum(r.values()) for r in bits.values()), 16) - 1,
                )
                for t in study.SHARED:
                    if set(s) < set(t):
                        self.assertGreaterEqual(m["best"], v["masks"][t]["best"])

    def test_ties_fail_and_pair_weights_are_distinct(self):
        cases = {("desert-1", 0): counted(["AAAA"], ["BAAA"], 1)}
        self.assertFalse(study.compare(cases)["predicted_strict_lead"])
        cases["desert-1", 1] = counted(["AAAA"], ["ABAA"], 1)
        self.assertTrue(study.compare(cases)["predicted_strict_lead"])
        cases["desert-2", 0] = counted(["AAAA"], ["AAAA"], 2)
        r = study.compare(cases)
        self.assertEqual(r["weights"]["12"], dict(pairs="1/3", tracks="1/2", prefixes="1/2"))
        self.assertEqual(r["matched"]["12"], dict(win=2, tie=1, loss=0))
        self.assertEqual(r["matched"]["34"], dict(win=0, tie=3, loss=0))

    def test_transitions_from_the_same_anchors(self):
        abc = ["AAAA", "BABA"]
        w = profile(abc, ["BBBB", "BABA"])
        x = profile(["AAAA"], ["BBBB", "BBAA"])
        y = profile(["AAAA"], ["BBBB", "ABAA", "AABA"])
        z = profile(["BBBB"], ["BBAB"])
        counts = study.transitions([w, x, y, z])
        self.assertEqual(counts["transition"]["unresolved"]["full"], 1)
        self.assertEqual(counts["transition"]["unresolved"]["both"], 1)
        self.assertEqual(counts["transition"]["ending"]["late"], 1)
        self.assertEqual(counts["transition"]["unavailable"]["early"], 1)
        self.assertEqual(counts["expanded"][""]["gained"], 1)
        self.assertEqual(counts["expanded"]["1234"]["gained"], 1)

    def test_orientation_and_extremes(self):
        pairs, logs = {}, {}
        # A hand-built crossed pair, its reverse, two openings with a common option, and an empty arm.
        for i, (a, b) in enumerate([(["AAAB"], ["BBBA"]), (["AAAA"], ["BBBB"]), (["ABBA"], ["ABBA"]), ([], ["AAAA"])]):
            key = ("track" + str(i // 2), i)
            case = profile(a, b)
            pairs[key] = dict(**case, prefix=i // 2)
            logs[key] = {
                o: {w: {"finish_ms": 5 if success else None} for w, success in row.items()}
                for o, row in cells(a, b).items()
            }
        result = report.comparisons(pairs, logs)
        self.assertEqual(result["own"], {"1": 2, "2": 2, "3": 2, "4": 1})
        self.assertEqual(result["crossed"], {"1": 0, "2": 0, "3": 0, "4": 1})
        self.assertEqual(result["patterns"], {"000000": 3, "111111": 1})
        pairs["track0", 0]["mandatory"] = ""
        self.assertRaises(ValueError, report.comparisons, pairs, logs)

    def test_crossing_and_charges(self):
        f = 10200
        row = dict(finish_ms=f, base_ms=10000, checkpoint_limits=[5100, 7000], verified=True, ticks=30)
        check = dict(
            fresh_process_verified=True,
            candidate_crossings=[5100, 7001],
            reference_crossings=[3100, 5000],
            strict_violations=[dict(checkpoint=1, frame=7001, limit=7000)],
            verification_replay_ticks=10000 + 2 * f,
        )
        e = dict(row=row, verification=check, acquisition_verification_replay_ticks=f)
        self.assertEqual(study.reduced(e)["late_crossings"], 1)
        self.assertEqual(study.cost(10000, row), dict(ticks=30, replay=40600))
        check["strict_violations"] = []
        self.assertRaises(ValueError, study.reduced, e)
        check["candidate_crossings"][-1] = 7000
        self.assertEqual(study.reduced(e)["late_crossings"], 0)
        e["acquisition_verification_replay_ticks"] += 1
        self.assertRaises(ValueError, study.reduced, e)
        self.assertEqual(study.cost(10000, dict(ticks=30, finish_ms=None)), dict(ticks=30, replay=0))

    def test_all_anchor_repetitions_in_memory(self):
        cases, rows, checks = synthetic()
        files, h = report.generate(cases, rows, checks)
        self.assertEqual([h["masks"][s]["joint"] for s in study.EARLIER], [52, 15, 37, 15])
        self.assertEqual([h["masks"][s]["finishes"] for s in study.EARLIER], [106, 69, 91, 69])
        self.assertEqual(h["masks"][""]["fast"], 103)
        self.assertEqual(h["masks"]["12"]["fast"], 60)
        self.assertEqual(h["masks"]["34"]["fast"], 76)
        self.assertFalse(h["predicted_strict_lead"])
        self.assertEqual(checks["finishes"], 555)
        self.assertEqual(len(files), len(report.HEAD) + 6)
        for path, payload in files.items():
            if path.suffix == ".json":
                self.assertEqual(json.loads(payload)["positions"]["feasible"], 52)
            if path.name == "segments-choices.csv":
                self.assertEqual(len(payload.splitlines()), 865)
            if path.name == "segments-cells.csv":
                self.assertEqual(len(payload.splitlines()), 1729)
        checks["ticks"] += 1
        self.assertRaises(ValueError, report.generate, cases, rows, checks)


if __name__ == "__main__":
    unittest.main()
