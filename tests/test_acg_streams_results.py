"""Exercise repeat-study reporting only on constructed cases and the closed original round."""

import csv
import io
import json
import random
import sys
import unittest
from fractions import Fraction
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_streams_report as report
import acg_streams_results as study


def board(mask):
    return {who: dict(zip(study.WINDOWS, mask[4 * i : 4 * i + 4], strict=True)) for i, who in enumerate("AB")}


def repeat_parent():
    fast = study.fast
    original = fast.index(study.read(fast.FOLDER / "play/results.json"))
    probes = fast.index(study.read(fast.FOLDER / "probes/results.json"))
    frozen = {tuple(e["pair"]): e for e in study.read(fast.FOLDER / "decisions.json")["choices"]}
    copies = {(*j, k): entry for j, entry in original.items() for k in (1, 2, 3)}
    return study.collect(original, copies, frozen, probes), frozen


class Repetition(unittest.TestCase):
    def test_all_masks_and_alternation(self):
        both = list(product([0, 1], repeat=8))
        for v in both:
            case = board(v)
            d = study.compare([case] * 4, "A", "B")
            self.assertEqual(d["changed_cells"], 0)
            self.assertFalse(d["changed_direction"])
            self.assertEqual(d["full"]["last"]["margin"], d["rounds"][0]["direction"])
            self.assertEqual(d["full"]["first"]["margin"], -d["rounds"][0]["direction"])
            self.assertEqual(d["rounds"][1]["regret_first"], 0)
            self.assertEqual(d["rounds"][1]["regret_last"], 0)
            c = board(tuple(1 - x for x in v))
            variable = study.compare([case, c, c, c], "B", "A")
            self.assertEqual(variable["changed_cells"], 8)
            self.assertLessEqual(variable["full"]["last"]["margin"], variable["fresh"]["last"]["margin"])

    def test_no_one_can_switch_the_scheduled_assignment(self):
        # Both openings require the same complete window. That window changes.
        aa = board([1, 0, 0, 0, 1, 0, 0, 0])
        bb = board([0, 0, 0, 1, 0, 0, 0, 1])
        d = study.compare([aa, bb, aa, bb], "A", "B")
        self.assertFalse(d["changed_direction"])
        self.assertEqual(d["changed_cells"], 4)
        for key in ("first", "last"):
            for x in d["rounds"]:
                self.assertEqual(x[key], 2)
            self.assertEqual(d["full"][key]["margin"], -2)
            self.assertEqual(d["rounds"][1]["transfer_" + key], 0)
            self.assertEqual(d["rounds"][1]["regret_" + key], 2)

    def test_transfer_uniform_over_original_ties(self):
        empty = board([0] * 8)
        nonzero = board([0, 1, 0, 0, 0, 1, 0, 1])
        data = study.compare([empty, nonzero, empty, nonzero], "A", "B")
        row = data["rounds"][1]
        self.assertEqual(row["transfer_last"], Fraction(3, 4))
        self.assertEqual(row["transfer_first"], Fraction(3, 4))
        self.assertEqual(row["last"], 2)
        self.assertEqual(row["coin"], 1)
        self.assertEqual(row["fast"], 0)
        self.assertEqual(row["probe"], 2)

    def test_minimax_separates_by_pair(self):
        rng = random.Random(29)
        for _ in range(12):
            sets = [
                study.compare([board([rng.randrange(2) for _ in range(8)]) for _ in range(4)], "A", "B")
                for _ in range(2)
            ]
            for mode, adversary in [("last", "first"), ("first", "last")]:

                def gap(i, j, k, sets=sets, mode=mode, adversary=adversary):
                    row = sets[i]["rounds"][k]
                    return row["n_" + mode][j] - row[adversary]

                choices = list(sets[0]["rounds"][0]["n_" + mode])
                exhaustive = max(
                    min(gap(0, i, k) + gap(1, j, m) for k, m in product(study.ROUNDS, repeat=2))
                    for i, j in product(choices, repeat=2)
                )
                self.assertEqual(exhaustive, sum(v["full"][mode]["margin"] for v in sets))

    def test_render_in_memory(self):
        cases, frozen = repeat_parent()
        s = study.aggregate(cases)
        self.assertEqual(s["margins"]["full"]["last"]["total"], 24)
        self.assertEqual(s["stability"]["cell_counts"], [373, 0, 0, 0, 179])
        self.assertEqual(s["rounds"][0]["rule_steps"], dict(own=984590861, fast=862346274, probe=851743180))
        self.assertEqual(s["rounds"][0]["steps"], 2189730980)
        work = dict(total=dict(jobs=1656, early=102, finishes=537, late_crossings=0, charged=0, replay=0, reserve=0))
        outputs = report.files(cases, frozen, s, work, {})
        for name, n in [("witnesses", 552), ("cells", 552), ("cases", 276)]:
            rows = list(csv.DictReader(io.StringIO(outputs[report.DATA / ("streams-" + name + ".csv")])))
            self.assertEqual(len(rows), n)
            self.assertTrue(all(None not in r for r in rows))
        self.assertEqual(len(json.loads(outputs[report.DATA / "streams-summary.json"])["tracks"]), 12)
        self.assertEqual(len(report.HEAD), 6)
        self.assertTrue(all(report.TEX / (name + ".tex") in outputs for name in report.HEAD))

    def test_fail_closed(self):
        with self.assertRaises(ValueError):
            study.compare([board([1] * 8)] * 3, "A", "A")
        with self.assertRaises(ValueError):
            study.compare([board([1] * 7 + [2])] * 4, "A", "A")
        with self.assertRaises(ValueError):
            study.compare([board([1] * 8)] * 4, "A", "C")
        with self.assertRaises(ValueError):
            study.charge(
                dict(
                    row=dict(ticks=1, base_ms=1, finish_ms=2),
                    acquisition_verification_replay_ticks=0,
                    verification=dict(verification_replay_ticks=4),
                )
            )


if __name__ == "__main__":
    unittest.main()
