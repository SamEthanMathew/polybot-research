"""The fastest-lap schedule and decision file must precede any outcome lookup."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_fast_trials as t

PAIR = ("summer-5", 2)
A, B = t.ARMS


def probe(x=0, early=False, finish=False, frame=9000):
    return dict(
        handoff=dict(early=early, finished_during_playback=finish, frame=frame),
        choice=None if early or finish else dict(scores=dict(source=dict(value=x))),
    )


def times(a=49500, b=49505):
    return {(*PAIR, r): dict(row=dict(finish_ms=x)) for r, x in ((A, a), (B, b))}


class TestTrials(unittest.TestCase):
    def test_reverse_donor(self):
        choices = t.donor(PAIR, times(), {(*PAIR, A): probe(-5), (*PAIR, B): probe(-4)})
        self.assertEqual(choices, dict(pair=list(PAIR), fast="A", probe="B", tie=False))
        self.assertEqual(t.series("OB", A), (A, B))
        self.assertEqual(t.series("OB", B), (B, A))

    def test_ties(self):
        for aa, bb, expected in [(25000, 25000, "A"), (25001, 25000, "B")]:
            for v in (probe(27000), probe(early=True), probe(finish=True)):
                picks = t.donor(PAIR, times(aa, bb), {(*PAIR, A): v, (*PAIR, B): v})
                self.assertEqual(picks, dict(pair=list(PAIR), fast=expected, probe=expected, tie=True))

    def test_exits(self):
        ordered = [probe(finish=True, frame=8991), probe(finish=True), probe(-5), probe(10**6), probe(early=True)]
        self.assertEqual(sorted(ordered[::-1], key=t.rank), ordered)
        for u, v in zip(ordered[:-1], ordered[1:], strict=True):
            self.assertLess(t.rank(u), t.rank(v))
        with self.assertRaises(AssertionError):
            t.rank(probe(early=True, finish=True))

    def test_schedule(self):
        self.assertEqual(t.schedule("probes", [PAIR]), [(*PAIR, A), (*PAIR, B)])
        jobs = t.schedule("play", [PAIR])
        self.assertEqual([t.series(job[-1], job[-2]) for job in jobs[:4]], [(A, A), (A, B), (B, A), (B, B)])
        self.assertEqual(len(set(jobs)), 8)
        self.assertEqual(t.schedule("play", []), [])
        self.assertEqual(len(t.schedule("qualification", [])), 112)
        with self.assertRaises(ValueError):
            t.schedule("pilot", [PAIR])

    def test_budgets(self):
        baseline = 49577
        traces = baseline + 49625 + 49555
        self.assertEqual(t.suffices(baseline, 12000, traces, False), traces + 12000)
        for start in range(9000, 48000, 1000):
            self.assertGreater(
                t.suffices(baseline, start, traces, True), t.suffices(baseline, start + 1000, traces, True)
            )
        with self.assertRaises(AssertionError):
            t.suffices(baseline, 8000, traces, True)

    def test_immutable_choice(self):
        params = {p + "_sha256": "F" * 64 for p in ("generation", "qualification", "probes")}
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "decisions.json"
            obs = {(*PAIR, A): probe(-1), (*PAIR, B): probe(-2)}
            package = (params, [PAIR], times(), obs)
            with patch.object(t, "DECISIONS", target), patch.object(t.x, "RAW", Path(tmp)):
                with self.assertRaises(FileNotFoundError):
                    t.fixed_choices(*package, False)
                first = t.fixed_choices(*package, True)
                self.assertEqual(t.fixed_choices(*package, False), first)
                with self.assertRaises(FileExistsError):
                    t.fixed_choices(*package, True)
                obs[*PAIR, A] = probe(-3)
                with self.assertRaises(AssertionError):
                    t.fixed_choices(*package, False)

    def test_endpoints(self):
        seed = 883000000
        counts = t.g.draws(seed, 16000)
        step = dict(a=9000, index=-1, steps=129, draws=counts[10])
        trial = dict(
            base_ms=15700,
            b=1000,
            reference_ticks=47400,
            limit_ms=16000,
            handoff=dict(frame=9000, early=False, finished_during_playback=False),
            draws=counts[9],
            path=[step],
            end_frame=9000,
            stream=seed,
            finish_ms=None,
            ticks=47400 + 9000 + 129,
            terminal="no_candidate",
        )
        t.check_path(trial, None)
        trial["ticks"] -= 1
        with self.assertRaises(AssertionError):
            t.check_path(trial, None)
        trial["ticks"] += 1
        step["draws"] -= 1
        with self.assertRaises(AssertionError):
            t.check_path(trial, None)


if __name__ == "__main__":
    unittest.main()
