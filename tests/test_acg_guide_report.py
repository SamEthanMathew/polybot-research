"""Synthetic handoffs. No game, local runs or recovery outcomes are read."""

import sys
import unittest
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_guide_audit as independent
import acg_guide_report as report
import acg_layout_predict as predictor


def toy(early=False, locked=False):
    key = ("desert-2", 0, "standard", "exchange", 8000)
    durations = dict(source=16000, standard=15800, once=16100)
    t = 8400 if early or locked else 9000
    sig = {g: g * 2 for g in durations}
    scores = {}
    for g, d in durations.items():
        error = {"source": 4, "standard": 4, "once": 0}[g]
        scores[g] = dict(
            duration=d,
            matched_tick=t,
            lag=0,
            checkpoint=0,
            same_checkpoint=True,
            distance_m=error,
            heading_deg=0,
            signed_deficit_mps=-1,
            value=100 * error,
            estimate=d + 100 * error,
        )
    choice = (
        None
        if early or locked
        else dict(by_score=dict(guide="once", ties=1), by_time=dict(guide="standard", ties=1), scores=scores)
    )
    handoff = dict(frame=t, early=early, finished_during_playback=locked, checkpoint=0)
    p = dict(
        b=1000,
        h=8000,
        track=key[0],
        donor="once",
        guide_sha256=sig,
        base_ms=16000,
        reference_ticks=sum(durations.values()),
        handoff=handoff,
        choice=choice,
    )
    generation = {(*key[:2], g): dict(row=dict(finish_ms=d)) for g, d in durations.items() if g != "source"}
    entries = {}
    for i, (g, d) in enumerate(durations.items()):
        finish = t if locked else (None if early or g != "once" else 15700)
        terminal = "deadline" if early else ("finish" if finish else "no_candidate")
        total = sum(durations.values()) + t
        if choice:
            total += 24010
        path = [] if not choice else [dict(steps=24010, index=1 if finish else -1)]
        row = {**p, "guide_sha256": sig[g]}
        row.update(
            guide=g,
            guide_ms=d,
            ticks=total,
            terminal=terminal,
            finish_ms=finish,
            input_sha256="toy" if finish else None,
            end_frame=finish or t,
            limit_ms=16300,
            path=path,
            lock_matches_guide=g == "once",
            prefix_through_handoff_matches_guide=False if choice else None,
            guide_window_covers_final=True,
            cap=20_000_000,
            cpu_us=25 + i,
            wall_ms=50 + i,
        )
        v = (
            dict(
                strict_violations=[],
                verification_replay_ticks=16000 + 2 * finish,
                verifier_calls=1,
                cpu_us=30,
                wall_ms=52,
            )
            if finish
            else None
        )
        entries[*key, g] = dict(
            job=[*key, g],
            row=row,
            verification=v,
            wall_ms=120 + i,
            acquisition_verifier_calls=int(bool(finish)),
            acquisition_verification_replay_ticks=finish or 0,
        )
    return key, generation, {key: dict(row=p)}, entries


class GuideSelection(unittest.TestCase):
    def test_join_and_accounting(self):
        cases = []
        chosen = []
        for is_early, locked in [(False, False), (True, False), (False, True)]:
            key, arms, pred, branches = toy(is_early, locked)
            cases.extend(report.assemble(arms, pred, branches))
            chosen.append((pred[key]["row"], {g: branches[*key, g] for g in report.GUIDES}))
        counted = report.tally(cases)
        audit = independent.summarize(chosen)
        audit["tracks"] = {}
        report.compare_audit({"pooled": {"exchange_8000": counted}}, {"conditions": {"exchange_8000": audit}})
        self.assertEqual(counted["n"], 3)
        self.assertEqual(counted["decisions"], 1)
        self.assertEqual(counted["differs_from_fastest"], 1)
        self.assertEqual(counted["vs"]["fastest"], dict(both=1, first_only=1, second_only=0, neither=1))
        self.assertEqual(counted["policies"]["score"]["work"]["cpu_us"], 77)
        self.assertEqual(counted["policies"]["score"]["gain_over_fastest_ms"], 100 + (15800 - 8400))
        self.assertEqual(counted["policies"]["fastest"]["gain_over_fastest_ms"], 15800 - 8400)
        self.assertEqual(counted["any_finish"], 2)
        self.assertEqual(counted["differing_outcome"], 1)
        self.assertEqual(report.tally([])["n"], 0)
        self.assertEqual(report.tally([])["policies"]["score"]["finishes"], 0)

    def test_reject_changed_choice(self):
        key, arms, pred, branches = toy()
        changed = deepcopy(pred)
        changed[key]["row"]["choice"]["by_score"]["guide"] = "source"
        with self.assertRaises(ValueError):
            report.assemble(arms, changed, branches)
        key, arms, pred, branches = toy(True)
        branches[*key, "once"]["row"]["ticks"] += 1
        with self.assertRaises(ValueError):
            report.assemble(arms, pred, branches)

    def test_recompute_scores(self):
        key, arms, pred, branches = toy()
        p = pred[key]["row"]
        durations = {g: branches[*key, g]["row"]["guide_ms"] for g in report.GUIDES}
        progress = {g: [] for g in report.GUIDES}

        def check():
            predictor.check_choice(p["choice"], p["handoff"], durations, progress, p["guide_sha256"])

        check()
        progress["once"] = [p["handoff"]["frame"]]
        with self.assertRaises(AssertionError):
            check()
        progress["once"] = []
        p["choice"]["scores"]["once"]["lag"] = -1
        with self.assertRaises(AssertionError):
            check()
        p["choice"]["scores"]["once"]["lag"] = 0
        p["choice"]["by_score"]["ties"] = 2
        with self.assertRaises(AssertionError):
            check()


if __name__ == "__main__":
    unittest.main()
