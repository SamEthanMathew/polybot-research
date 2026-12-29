"""Exercise the report with synthetic rows built from the already closed starting-guide records."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import acg_trace_report as report
from test_acg_trace_audit import digest, synthetic


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = report.earlier()
        cls.parents = report.audit.sources()
        cls.jobs = [synthetic(job, cls.old[job]) for job in cls.parents]

    def test_joins_and_histories(self):
        counts, histories = report.compare(self.old, self.jobs[::-1])
        self.assertEqual(histories, 404)
        self.assertEqual(counts["decisions_and_outcome"], 432)
        self.assertEqual(counts["finish_input"], 185)
        with self.assertRaises(ValueError):
            report.compare(self.old, self.jobs[:-1] + self.jobs[:1])

    def test_full_report(self):
        data = dict(
            study="layouts/trace-control",
            completed=True,
            manifest_sha256=digest("synthetic"),
            parameters=report.audit.parameters(),
            jobs=self.jobs,
        )
        summary = report.audit.audit(data, self.parents)
        counts, histories = report.compare(self.old, self.jobs)
        self.assertTrue(all(v == summary["counts"][k] for k, v in counts.items()))
        summary["histories"] = histories
        self.assertEqual(len(report.table(summary["groups"])), 7)
        text = report.render(summary)
        self.assertIn("404 distinct", text)
        self.assertIn("185 finishes in common", text)
        self.assertIn("produced 0 late crossings", text)

    def test_header_change_is_not_a_failed_search(self):
        job = next(iter(self.old))
        repeat = synthetic(job, self.old[job])
        repeat["row"]["regions"]["header_sha256"] = digest("different")
        counts, _ = report.compare({job: self.old[job]}, [repeat])
        self.assertEqual(counts["one_three_header"], 0)
        self.assertEqual(counts["decisions_and_outcome"], 1)


if __name__ == "__main__":
    unittest.main()
