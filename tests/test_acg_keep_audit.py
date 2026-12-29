"""Check closed Nine tables and synthetic menus with string-based reference choices."""

import csv
from itertools import product
from pathlib import Path
from unittest import TestCase

from tools.acg_keep_audit import verify

NINE = Path(__file__).resolve().parents[1] / "results/research/acg-followup/layouts"
WORDS = ["".join(w) for w in product("AB", repeat=4)]
OLD = {"AAAA", "AABB", "BBAA", "BBBB"}
METRICS = ("finishes", "two", "charged", "cells", "played", "exits")


def closed_table(name):
    with (NINE / f"segments-{name}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def toy(a, b, faster="A"):
    # Tied saved times select A. Distinct cell costs expose incorrect retry charges.
    pair = dict(
        track="example",
        replicate="0",
        faster=faster,
        saved_a_ms="20000",
        saved_b_ms="20000" if faster == "A" else "19999",
    )
    cells = []
    for i, (o, w) in enumerate(product("AB", WORDS)):
        hit = w in (a if o == "A" else b)
        ticks = 30000 + i
        replay = 20000 + 3 * 20100 if hit else 0
        cells.append(
            dict(
                track="example",
                replicate="0",
                opening=o,
                window=w,
                original=str(int(w in OLD)),
                base_ms="20000",
                played="8000" if hit else "7200",
                terminal="finish" if hit else "deadline",
                finish_ms="20100" if hit else "",
                ticks=str(ticks),
                replay=str(replay),
                charged=str(ticks + replay),
            )
        )
    return [pair], cells


class KeepAuditTests(TestCase):
    def test_closed_nine(self):
        pairs, cells = closed_table("pairs"), closed_table("cells")
        out = verify(pairs, cells)
        self.assertEqual(verify(pairs[::-1], cells[::-1]), out)
        self.assertEqual(out["pairs"], 54)
        self.assertEqual(out["positions"], {"12": 17, "13": 19, "14": 19, "23": 39, "24": 40, "34": 42})
        self.assertEqual(out["matched"], dict(wins=4, draws=49, losses=1))
        self.assertEqual(out["receivers"], dict(both=10, only1=34, only2=3, neither=61))
        self.assertEqual(out["differences"], {"-2": 0, "-1": 3, "0": 24, "1": 20, "2": 7})
        menus = {
            "intersection": (91, 37, 2402466866, 432, 3456000, 0),
            "keep1": (95, 41, 4294870948, 864, 6909224, 4),
            "keep2": (92, 38, 3292155082, 864, 6871376, 44),
            "original": (91, 37, 1667327727, 432, 3435300, 24),
            "all": (96, 42, 6080861523, 1728, 13739200, 96),
        }
        rules = {
            "keep1": (44, 13, 483107482, 108, 862806, 1),
            "keep2": (13, 1, 229606787, 108, 853372, 11),
            "fast": (76, 23, 592475624, 108, 864000, 0),
            "retry1": (83, 30, 715176423, 140, 1118806, 1),
            "retry2": (77, 24, 632464758, 140, 1116020, 4),
        }
        for kind, expected in (("menus", menus), ("rules", rules)):
            self.assertEqual(out[kind], {k: dict(zip(METRICS, v, strict=True)) for k, v in expected.items()})

    def test_single_success_per_opening_all_256_word_pairs(self):
        for a, b in product(WORDS, repeat=2):
            out = verify(*toy({a}, {b}))
            for mask, count in out["positions"].items():
                shared = all(a[int(i) - 1] == b[int(i) - 1] for i in mask)
                self.assertEqual(count, int(shared), (a, b, mask))
            for menu, (x, y) in {
                "all": (True, True),
                "original": (a in OLD, b in OLD),
                "keep1": (a[0] == "A", b[0] == "B"),
                "keep2": (a[1] == "A", b[1] == "B"),
                "intersection": (a[:2] == "AA", b[:2] == "BB"),
            }.items():
                joint = int(x and y and a[2:] == b[2:])
                self.assertEqual(out["menus"][menu]["two"], joint, (a, b, menu))
                self.assertEqual(out["menus"][menu]["finishes"], int(x or y) + joint)

    def test_all_six_reciprocal_and_fast_cells_for_both_donors(self):
        for donor, bits in product("AB", product((0, 1), repeat=6)):
            aa, bb, ab, ba = (start + donor * 2 for start in ("AA", "BB", "AB", "BA"))
            a = {w for w, hit in zip((aa, ab, ba), bits[::2], strict=True) if hit}
            b = {w for w, hit in zip((bb, ba, ab), bits[1::2], strict=True) if hit}
            pairs, cells = toy(a, b, donor)
            trials = {(c["opening"], c["window"]): c for c in cells}
            out = verify(pairs, cells)
            gap = sum(bits[2:4]) - sum(bits[4:])
            self.assertEqual(out["differences"][str(gap)], 1)
            for name, left, right in (("retry1", ab, ba), ("retry2", ba, ab)):
                paid = [trials["A", aa], trials["B", bb]]
                if aa not in a:
                    paid.append(trials["A", left])
                if bb not in b:
                    paid.append(trials["B", right])
                hits = int(aa in a or left in a) + int(bb in b or right in b)
                self.assertEqual(
                    out["rules"][name],
                    dict(
                        finishes=hits,
                        two=int(hits == 2),
                        cells=len(paid),
                        charged=sum(int(c["charged"]) for c in paid),
                        played=sum(int(c["played"]) for c in paid),
                        exits=sum(c["terminal"] == "deadline" for c in paid),
                    ),
                )

    def test_empty_and_full_menus_charge_every_trial(self):
        for hits in (set(), set(WORDS)):
            out = verify(*toy(hits, hits))
            self.assertEqual(out["matched"], dict(wins=0, draws=1, losses=0))
            for name, row in out["menus"].items():
                self.assertEqual(row["finishes"], 2 if hits else 0)
                self.assertEqual(row["exits"], 0 if hits else row["cells"])
                size = {"original": 8, "all": 32, "intersection": 8}.get(name, 16)
                self.assertEqual(row["cells"], size)

    def test_duplicate_missing_or_corrupt_input(self):
        p, c = toy({"AAAA"}, set())
        for pairs, cells in (([], []), (p + p, c), (p, c + c[:1]), (p, c[:-1]), ([dict(p[0], faster="B")], c)):
            with self.assertRaises(ValueError):
                verify(pairs, cells)
        for changes in (
            dict(track="absent"),
            dict(opening="C"),
            dict(window="BAAB"),
            dict(original="0"),
            dict(played="7000"),
            dict(terminal="deadline"),
            dict(finish_ms="20000"),
            dict(replay="0", charged=c[0]["ticks"]),
            dict(charged="0"),
            dict(terminal="", finish_ms="", replay="0", charged=c[0]["ticks"]),
        ):
            with self.assertRaises(ValueError):
                verify(p, [dict(c[0], **changes), *c[1:]])
