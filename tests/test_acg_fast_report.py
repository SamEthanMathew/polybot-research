"""Exercise every report table on synthetic controls and a deliberately sparse selection."""

import sys
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import acg_fast_report as report
import test_acg_fast_audit as synth


class ProspectiveTables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prior = synth.synthetic_labels()
        cls.enterClassContext(patch.object(synth.audit, "PRIOR", synth.digest(prior)))
        gen = synth.make_generation(synth.audit._streams(prior), prior, selected=True)
        selection = synth.make_qualification(gen)
        probes, decisions, play = synth.later_stages(gen, selection)
        cls.ledgers = gen, selection, probes, play, decisions
        cls.expected = synth.audit.play(play, gen, selection, probes, decisions)

    def test_sparse_sample_and_charges(self):
        data, flow, pairs = report.calculate(*self.ledgers)
        report.cross_check(data, self.expected)
        d = data["All"]["performance"]
        self.assertEqual((len(flow), len(pairs)), (112, 1))
        self.assertEqual(d["coin"], "3/2")
        self.assertEqual(d["playback"], 18000)
        self.assertEqual(d["probe_last"]["probes"], 2 * (3 * synth.T + 1 + 9000))
        self.assertEqual(data["Nine"]["selection"]["eligible"], 0)
        self.assertEqual(d["joint"]["first"], 0)
        self.assertEqual(d["joint"]["last"], 1)
        self.assertEqual(d["loss_types"]["first_only"], 1)
        self.assertEqual(d["comparisons"]["win"], 1)
        self.assertEqual(d["comparisons"]["drop"], 0)
        self.assertEqual(d["signed_pp"]["prefix"]["last_first"], "50")
        self.assertEqual(d["coin_detail"]["minus_first_pp"]["track"], "25")
        self.assertEqual((pairs[0]["B_BB_ms"], pairs[0]["B_AA_ms"]), (synth.T, None))
        self.assertEqual((d["first_wins"], d["last_wins"]), (0, 1))
        self.assertEqual(d["totals"]["a_last"], 1)
        report.csv_text(flow)
        report.csv_text(pairs)
        report.json_text(data)
        work = report.accounting(
            dict(zip(("generation", "qualification", "probes", "play"), self.ledgers[:-1], strict=True))
        )
        self.assertEqual(work["qualification"]["attempts"], 4)
        self.assertEqual(work["play"]["jobs"], 8)
        tables = report.make_tables(data)
        self.assertEqual(len(tables["fast-tracks"]), 17)
        self.assertEqual(len(tables["fast-weights"]), 6)
        self.assertEqual(report.HEADERS["fast-results"][1], "Pairs")
        for result in tables["fast-results"]:
            self.assertEqual(result[1], 1)
            self.assertEqual(sum(result[6:9]), result[1])
            self.assertEqual(next(r[1] for r in tables["fast-tracks"] if r[0] == result[0]), 2 * result[1])
        for k, rows in tables.items():
            report.tex_table("l" + "r" * (len(report.HEADERS[k]) - 1), report.HEADERS[k], rows)
        text = report.markdown(data, work, tables)
        self.assertIn("1 of 112", text)
        self.assertIn("1.5 expected", text)

    def test_matched_track_coverage(self):
        sample, _, _ = report.calculate(*self.ledgers)
        p = sample["All"]["performance"]
        prior = {name: {"source": {"tracks": {k: p for k in report.SETS[name]}}} for name in ("Five", "Nine")}
        ranks = report.common_tracks(sample, prior)
        self.assertEqual(sorted(len(row["tracks"]) for row in ranks.values()), [0, 1])
        represented = next(v for v in ranks.values() if v["tracks"])
        self.assertEqual(represented["earlier"], represented["faster"])
        self.assertIn("earlier", report.coverage_table(ranks))
        sample["Five" if ranks["Five"]["tracks"] else "Nine"]["performance"]["signed_pp"]["track"]["last_first"] = "1"
        with self.assertRaises(ValueError):
            report.common_tracks(sample, prior)

    def test_mismatched_probe(self):
        gen, q, probes, play, choices = self.ledgers
        altered = deepcopy(probes)
        altered["jobs"][0]["row"]["handoff"]["frame"] -= 1
        with self.assertRaises(ValueError):
            report.calculate(gen, q, altered, play, choices)

    def test_donor_and_coverage(self):
        gen, q, probes, play, choices = self.ledgers
        corrupted = deepcopy(choices)
        corrupted["choices"][0]["probe"] = "A"
        with self.assertRaises(ValueError):
            report.calculate(gen, q, probes, play, corrupted)
        with self.assertRaises(ValueError):
            report.calculate(gen, q, probes, dict(play, jobs=play["jobs"][:-1]), choices)


if __name__ == "__main__":
    unittest.main()
