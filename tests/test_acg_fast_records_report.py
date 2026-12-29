"""Check full assignment provenance separately from matches across the same applied controls."""

import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_fast_records_report as report


class Repeated(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.play, cls.new, cls.arms = [
            report.read(report.DIR / phase / "results.json")["jobs"] for phase in ("play", "record-check", "generation")
        ]

    def compare(self, records):
        return report.compare(self.play, records, self.arms)

    def test_closed_results(self):
        data = report.verify()
        self.assertEqual(len(data["groups"]), 13)
        self.assertEqual(sum(g["raw"] > 1 for g in data["groups"]), 10)
        self.assertEqual(data["handoff_mismatches"], [])
        self.assertEqual(data["totals"]["next_ticks"], 56_000)
        self.assertEqual(data["totals"]["ticks"], 4_685_533)
        self.assertEqual(
            data["differences"], dict(comparisons=118, raw=110, header=0, fields=0, numeric=0, tail=110, continuation=0)
        )

    def test_keep_failures_in_summary(self):
        test = copy.deepcopy(self.new)
        test[0]["row"]["handoff"]["checkpoint"] += 1
        test[0]["row"]["next"]["fields_sha256"] = "a" * 64
        result = self.compare(test)
        self.assertEqual(result["handoff_mismatches"], [test[0]["job"]])
        self.assertEqual(result["differences"]["continuation"], 5)
        self.assertEqual(result["groups"][0]["next_fields"], 2)

    def test_preserve_selection_and_order(self):
        for records in (self.new[::-1], self.new[1:], self.new[:-1] + self.new[:1]):
            with self.assertRaises(ValueError):
                self.compare(records)

    def test_enforce_integrity(self):
        for part, field, value in [
            ("lengths", "source", 999),
            ("regions", "end", 228),
            ("handoff", "state_sha256", "!"),
            ("next", "ticks", 999),
            ("next", "finished", 1),
            (None, "reference_ticks", 99),
            (None, "ticks", 0),
        ]:
            with self.subTest(field=field):
                test = copy.deepcopy(self.new)
                row = test[0]["row"]
                (row[part] if part else row)[field] = value
                with self.assertRaises(ValueError):
                    self.compare(test)

    def test_detect_inconsistent_split(self):
        rows = [copy.deepcopy(self.new[i]["row"]) for i in (0, 1)]
        rows[0]["regions"] = rows[1]["regions"]
        with self.assertRaisesRegex(ValueError, "record partition"):
            report.group(report.history(self.new[0]), rows)


if __name__ == "__main__":
    unittest.main()
