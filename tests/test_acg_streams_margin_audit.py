"""Desk checks with synthetic success grids. No simulation or project data."""

import sys
from fractions import Fraction
from itertools import product
from pathlib import Path
from unittest import TestCase, main

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from acg_streams_margin_audit import audit_rounds

# Independent 4 by 4 payoff table, row-major in A's and B's window indices.
WINDOWS = ("AA", "AB", "BA", "BB")
FIRST = (0, 1, 4, 5, 10, 11, 14, 15)
LAST = (0, 2, 5, 7, 8, 10, 13, 15)


def board(mask):
    return {
        player: {w: (mask >> (base + i)) & 1 for i, w in enumerate(WINDOWS)} for player, base in (("A", 0), ("B", 4))
    }


def assignment(index):
    return WINDOWS[index // 4], WINDOWS[index % 4]


def payoffs(mask):
    return [((mask >> a) & 1) + ((mask >> b) & 1) for a in range(4) for b in range(4, 8)]


def brute_force(tables, indices, fixed, replies):
    # Let the adversary select any joint (round, reply) against each move.
    worst = {j: min((tables[r][j] - tables[r][k], r, k) for r, k in product(indices, replies)) for j in fixed}
    value = max(result[0] for result in worst.values())
    winners = sorted(j for j in fixed if worst[j][0] == value)
    _, r, k = worst[winners[0]]
    return {
        "margin": value,
        "assignment": assignment(winners[0]),
        "round": r,
        "reply": assignment(k),
        "ties": [assignment(j) for j in winners],
    }


class StreamsAuditTests(TestCase):
    def test_all_256_single_round_tables(self):
        for mask in range(256):
            with self.subTest(mask=mask):
                grid = [mask, mask ^ 255, 0, 255]
                result = audit_rounds(list(map(board, grid)), "A", "B")
                row = result["rounds"][0]
                scores = payoffs(mask)
                self.assertEqual(row["free"], max(scores))
                self.assertEqual(row["both"], max(scores[::5]))
                self.assertEqual(row["uniform"], Fraction(sum(scores), 16))
                self.assertEqual(row["coin"], Fraction(scores[2] + scores[7], 2))
                for label, j in (("fast", 2), ("probe", 7), ("own", 3), ("late", 6), ("early", 9), ("borrowed", 12)):
                    self.assertEqual(row[label], scores[j])
                for label, moves in (("first", FIRST), ("last", LAST)):
                    counts = {assignment(j): scores[j] for j in moves}
                    best = max(counts.values())
                    hits = sum(n == 2 for n in counts.values())
                    winners = [j for j in moves if scores[j] == best]
                    self.assertEqual(row["n_" + label], counts)
                    self.assertEqual(row[label], best)
                    self.assertEqual(row["k_" + label], hits)
                    self.assertEqual(row["p_" + label], Fraction(hits, 8))
                    self.assertEqual(row["winners_" + label], list(map(assignment, winners)))
                    for r, other_mask in enumerate(grid):
                        other = payoffs(other_mask)
                        mean = sum(Fraction(other[j], len(winners)) for j in winners)
                        actual = result["rounds"][r]
                        self.assertIsInstance(actual["transfer_" + label], Fraction)
                        self.assertEqual(actual["transfer_" + label], mean)
                        regret = max(other[j] for j in moves) - mean
                        self.assertEqual(actual["regret_" + label], regret)
                self.assertEqual(row["direction"], row["last"] - row["first"])
                self.assertEqual(row["fast_rescue"], scores[2] == 2 and row["first"] < 2)
                self.assertEqual(result["changed_cells"], 8)
                self.assertEqual(result["cell_counts"], {opening: dict.fromkeys(WINDOWS, 2) for opening in ("A", "B")})

    def test_exhaustive_four_round_game(self):
        # All 5^4 grids on this alphabet, including ties, opposing signs,
        # ineligible double finishes, and conflicts between streams.
        for grid in product((0x00, 0x21, 0x41, 0x88, 0xFF), repeat=4):
            tables = list(map(payoffs, grid))
            result = audit_rounds(list(map(board, grid)), "B", "A")
            signs = {max(t[j] for j in LAST) - max(t[j] for j in FIRST) for t in tables}
            self.assertEqual(result["changed_direction"], len(signs) > 1, grid)
            for which, indices in (("full", range(4)), ("fresh", range(1, 4))):
                for rule, choices, replies in (
                    ("first", FIRST, LAST),
                    ("last", LAST, FIRST),
                    ("fast", (7,), FIRST),
                    ("probe", (2,), FIRST),
                ):
                    self.assertEqual(
                        result[which][rule], brute_force(tables, indices, choices, replies), (grid, which, rule)
                    )

    def test_adaptive_winner_cannot_always_be_fixed(self):
        result = audit_rounds(list(map(board, (0x33, 0xCC, 0xCC, 0xCC))), "A", "A")
        self.assertTrue(all(row["last"] == row["first"] == 2 for row in result["rounds"]))
        self.assertEqual(result["full"]["last"]["margin"], -1)
        self.assertEqual(result["full"]["first"]["margin"], -2)
        self.assertEqual(result["fresh"]["last"]["margin"], 0)
        self.assertEqual(result["fresh"]["last"]["round"], 1)
        self.assertEqual(result["full"]["fast"], result["full"]["probe"])

    def test_nonbinary_fraction_for_three_original_winners(self):
        result = audit_rounds(list(map(board, (0x57, 0x01, 0x01, 0x01))), "A", "B")
        self.assertEqual(result["rounds"][1]["transfer_first"], Fraction(1, 3))
        self.assertEqual(result["rounds"][1]["regret_first"], Fraction(2, 3))
        self.assertEqual(result["rounds"][1]["transfer_last"], Fraction(1, 2))
        for row in result["rounds"]:
            for key in ("coin", "uniform", "p_first", "p_last", "regret_first", "regret_last"):
                self.assertIsInstance(row[key], Fraction)

    def test_changed_cells_include_only_nonconstant_histories(self):
        result = audit_rounds(list(map(board, (0x8F, 0x8E, 0x8C, 0x88))), "B", "B")
        self.assertEqual(result["changed_cells"], 3)
        self.assertEqual(
            result["cell_counts"],
            {
                "A": {"AA": 1, "AB": 2, "BA": 3, "BB": 4},
                "B": {"AA": 0, "AB": 0, "BA": 0, "BB": 4},
            },
        )

    def test_reject_invalid_inputs(self):
        valid = [board(0)] * 4
        for bad in (None, valid[:-1], valid + valid, [None] * 4, [{"A": {}, "B": {}}] * 4, [{"A": {}, "C": {}}] * 4):
            with self.assertRaises(ValueError):
                audit_rounds(bad, "A", "B")
        for bad in (True, False, -1, 2, 1.0, "1", None):
            changed = board(0)
            changed["B"]["BA"] = bad
            with self.assertRaises(ValueError):
                audit_rounds(valid[:3] + [changed], "A", "B")
        for donors in (("C", "A"), ("B", None), ("AB", "A")):
            with self.assertRaises(ValueError):
                audit_rounds(valid, *donors)


if __name__ == "__main__":
    main()
