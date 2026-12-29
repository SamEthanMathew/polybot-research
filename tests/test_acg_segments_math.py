"""Synthetic checks of the four-segment arithmetic without a game or ledger."""

from itertools import product
from unittest import TestCase

from tools.acg_segments_math import analyse


# A window is a four-bit integer here, with B=1 and the earliest slot high.
WORDS = tuple(f"{x:04b}".replace("0", "A").replace("1", "B") for x in range(16))
MASKS = tuple("".join(str(i + 1) for i in range(4) if x & (8 >> i)) for x in range(16))


def rows(a, b):
    # Reverse order to distinguish lexicographic witnesses from input order.
    return {
        player: {w: int(w in hits) for w in reversed(WORDS)}
        for player, hits in (("B", b), ("A", a))
    }


class SegmentMathTests(TestCase):
    def test_each_opening_constant_including_all_wins_and_all_losses(self):
        for a, b in product((0, 1), repeat=2):
            result = analyse(rows(WORDS if a else (), WORDS if b else ()), "A")
            self.assertEqual(set(result), {"masks", "distance", "mandatory", "minimal"})
            self.assertEqual(set(result["masks"]), set(MASKS))
            self.assertEqual(result["distance"], 0 if a and b else None)
            self.assertEqual(result["mandatory"], "" if a and b else None)
            self.assertEqual(result["minimal"], [""] if a and b else [])
            for mask, score in result["masks"].items():
                size = 256 >> len(mask)
                self.assertEqual(score, {
                    "best": a + b,
                    "two": size if a and b else 0,
                    "zero": 0 if a or b else size,
                    "choices": size,
                    "fast": a + b,
                    "fast_both": a * b,
                    "witness": ("AAAA", "AAAA"),
                })
                self.assertIs(type(score["fast_both"]), int)

    def test_all_single_winner_pairs_both_donors_and_every_mask(self):
        for a, b, donor in product(range(16), range(16), ("A", "B")):
            result = analyse(rows({WORDS[a]}, {WORDS[b]}), donor)
            difference = MASKS[a ^ b]
            self.assertEqual(result["distance"], len(difference))
            self.assertEqual(result["mandatory"], difference)
            self.assertEqual(result["minimal"], [difference])
            for bits, mask in enumerate(MASKS):
                # A fixed winner has 2^(4-|mask|) legal partners. Its first
                # partner has zeroes in all unconstrained positions.
                partners = 16 >> len(mask)
                both = int(((a ^ b) & bits) == 0)
                witness = (a, b) if both else min((a, a & bits), (b & bits, b))
                fast_a, fast_b = (0, 15 ^ bits) if donor == "A" else (bits, 15)
                fast = int(a == fast_a) + int(b == fast_b)
                self.assertEqual(result["masks"][mask], {
                    "best": 1 + both,
                    "two": both,
                    "zero": 16 * partners - 2 * partners + both,
                    "choices": 16 * partners,
                    "fast": fast,
                    "fast_both": int(fast == 2),
                    "witness": (WORDS[witness[0]], WORDS[witness[1]]),
                }, (a, b, donor, mask))

    def test_minimal_sets_can_be_longer_than_shortest_and_have_no_common_slot(self):
        result = analyse(rows({"AAAA"}, {"BAAA", "ABBA", "BABA", "BBBA"}), "B")
        self.assertEqual(result["distance"], 1)
        self.assertEqual(result["mandatory"], "")
        self.assertEqual(result["minimal"], ["1", "23"])
        self.assertEqual(result["masks"]["1"]["two"], 1)
        self.assertEqual(result["masks"]["12"]["two"], 0)

    def test_shared_mandatory_slot_does_not_suffice(self):
        result = analyse(rows({"AAAA"}, {"BBAA", "BABA", "BABB", "BBBB"}), "A")
        self.assertEqual(result["distance"], 2)
        self.assertEqual(result["mandatory"], "1")
        self.assertEqual(result["minimal"], ["12", "13"])
        self.assertEqual(result["masks"]["234"]["best"], 1)

    def test_rotating_positions_preserves_scores_and_sorts_minimal_sets_lexically(self):
        b = {"BAAA", "ABBA", "BABA", "BBBA"}
        original = analyse(rows({"AAAA"}, b), "A")
        rotated = analyse(rows({"AAAA"}, {w[1:] + w[0] for w in b}), "A")
        self.assertEqual(rotated["minimal"], ["12", "4"])
        shift = str.maketrans("1234", "4123")
        for mask, score in original["masks"].items():
            shifted = "".join(sorted(mask.translate(shift)))
            for field in ("best", "two", "zero", "choices", "fast", "fast_both"):
                self.assertEqual(score[field], rotated["masks"][shifted][field])

    def test_impossible_pair_still_has_lexicographic_one_finish_witness(self):
        result = analyse(rows(set(), {"BBBA", "BBBB"}), "B")
        self.assertIsNone(result["distance"])
        self.assertIsNone(result["mandatory"])
        self.assertEqual(result["minimal"], [])
        self.assertEqual(result["masks"]["14"]["witness"], ("BAAA", "BBBA"))

    def test_swapping_openings_suppliers_and_faster_lap_preserves_counts(self):
        a = {"AAAA", "AAAB", "AABA", "ABBB"}
        b = {"BAAA", "BABA", "BBBA", "BBBB"}
        swap = str.maketrans("AB", "BA")
        original = analyse(rows(a, b), "B")
        flipped = analyse(rows({w.translate(swap) for w in b},
                               {w.translate(swap) for w in a}), "A")
        for key in ("mandatory", "distance", "minimal"):
            self.assertEqual(original[key], flipped[key])
        for mask, score in original["masks"].items():
            for field in ("best", "two", "zero", "choices", "fast", "fast_both"):
                self.assertEqual(score[field], flipped["masks"][mask][field])
            # Each window has the same number of partners under a given mask.
            total = score["choices"] - score["zero"] + score["two"]
            self.assertEqual(total, (len(a) + len(b)) * (16 >> len(mask)))

    def test_invalid_inputs_are_rejected(self):
        valid = rows(set(), set())
        for donor in (None, "AB", "C", 0):
            with self.assertRaises(ValueError):
                analyse(valid, donor)
        for invalid in (None, [], {}, {"A": valid["A"]}, {"A": {}, "B": valid["B"]}):
            with self.assertRaises(ValueError):
                analyse(invalid, "A")
        malformed = rows(set(), set())
        malformed["B"]["ABAC"] = malformed["B"].pop("ABAB")
        with self.assertRaises(ValueError):
            analyse(malformed, "B")
        for bit in (2, -1, True, False, 1.0, None, "1"):
            invalid = rows(set(), set())
            invalid["A"]["AABA"] = bit
            with self.assertRaises(ValueError):
                analyse(invalid, "A")
