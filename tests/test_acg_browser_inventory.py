"""Exercise browser message accounting without creating a browser or reading a recording."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_browser_inventory as check
import acg_browser_worker as browser


class BrowserInventory(unittest.TestCase):
    def setUp(self):
        self.rows = [("bridge/generated", 49723)]
        self.reply = dict(
            chrome=browser.VERSION,
            assets=["", *browser.ASSETS],
            ready=True,
            restricted=True,
            elapsed_ms=200,
            answers=[True, False, False],
        )

    def test_shape(self):
        self.assertEqual(check.validate(self.rows, self.reply)["identifiers"], ["bridge/generated"])
        for item in [
            {"chrome": "2.0"},
            {"assets": ["elsewhere"]},
            {"restricted": False},
            {"ready": 1},
            {"answers": [1, 0, 0]},
            {"answers": [True, None, False]},
            {"answers": [True, False]},
            {"recording": "test"},
            {"elapsed_ms": 0},
        ]:
            with self.subTest(item), self.assertRaises(ValueError):
                check.validate(self.rows, self.reply | item)

    def test_mismatch_is_reported(self):
        for answers, bad in [([False, False, False], [0]), ([True, True, True], [-1, 1]), ([True, False, False], [])]:
            payload = check.validate(self.rows, self.reply | {"answers": answers})
            job, session = ("summer-5", 0), "history"
            ledger = dict(
                study="browser/" + session,
                completed=True,
                parameters={},
                jobs=[dict(status="completed", wall_ms=230, job=list(job), **payload)],
            )
            with (
                patch.object(check, "read", return_value=ledger),
                patch.object(check, "sha", return_value="hash"),
                patch.object(check, "inventory", return_value=({"bridge/generated": None}, {job: self.rows}, {}, [])),
            ):
                summary = check.verify_group(session)
                self.assertEqual([r["offset"] for r in summary["mismatches"]], bad)
                self.assertEqual(summary["accepted"] + summary["offset_rejected"], 3 - len(bad))

    def test_empty_group(self):
        data = dict(chrome=None, assets=[], ready=False, restricted=False, elapsed_ms=0, answers=[])
        self.assertFalse(check.validate([], data)["answers"])
        with self.assertRaises(ValueError):
            check.validate([], self.reply)


if __name__ == "__main__":
    unittest.main()
