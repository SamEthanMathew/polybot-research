"""Independent numerical checks with closed source controls and synthetic replacements only."""

import sys
import unittest
from copy import deepcopy
from itertools import product
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import acg_mixed_guides_audit as audit


def empty_or_exit(row):
    """Fixture for accounting. All synthetic live handoffs have an empty first pool."""
    frame = row["handoff"]["frame"]
    early = row["handoff"]["early"]
    path = (
        []
        if early
        else [dict(a=frame, draws=audit.draws(row["stream"], row["limit_ms"])[frame // 1000 + 1], steps=129, index=-1)]
    )
    row.update(
        path=path,
        end_frame=frame,
        ticks=row["reference_ticks"] + frame + (129 if path else 0),
        terminal="deadline" if early else "no_candidate",
        finish_ms=None,
        verified=None,
        input_sha256=None,
    )
    return dict(row=row, verification=None, acquisition_verifier_calls=0, acquisition_verification_replay_ticks=0)


def fake_crossed(pairs, blocks):
    # Cloning the source outcome permits tests of coincident guides and deliberate corruptions.
    mixed, intact = {}, {}
    for key, entry in blocks.items():
        ctx = pairs[key[:2]]
        for g in audit.ARMS:
            row = dict(entry["row"], guide=g, guide_ms=ctx["lengths"][g], guide_sha256=ctx["hashes"][g])
            mixed[*key, g] = dict(entry, row=row)
    for p, ctx in pairs.items():
        for a, order, g in product(audit.ARMS, audit.MODES, audit.GUIDES):
            probe = ctx["anchors"][a, order]
            mode = audit.MODES[order]
            intact[*p, a, mode, 3000, g] = object()  # Three-second data should never be inspected.
            geom = ctx["q"]["geometry"]
            limit, stream = probe["base_ms"] + 300, ctx["stream"]
            match = geom["windows"]["8000"][g] == probe["lock_sha256"]
            prefix = geom["source_prefix_sha256"] if g == "source" else geom["cut"][g]["prefix_sha256"]
            same = None if probe["handoff"]["early"] else match and prefix == probe["prefix_sha256"]
            row = dict(
                probe,
                stream=stream,
                guide=g,
                guide_ms=ctx["lengths"][g],
                guide_sha256=ctx["hashes"][g],
                guide_window_covers_final=True,
                limit_ms=limit,
                cap=audit.CAP,
                lock_matches_guide=match,
                checkpoint_limits=[t + 2000 for t in ctx["crossings"]["source"]],
                prefix_through_handoff_matches_guide=same,
                draws=audit.draws(stream, limit)[probe["b"] // 1000 + 8],
            )
            intact[*p, a, mode, 8000, g] = empty_or_exit(row)
    return mixed, intact


class Sharing(unittest.TestCase):
    def test_all_two_by_four_tables(self):
        for raw in product((0, 1), repeat=8):
            table = dict(zip(product(audit.ARMS, audit.ORDERS), raw, strict=True))
            result = audit.ceilings(table)
            # Convert Once from relative to absolute donor order before independent enumeration.
            a, b = raw[:4], raw[4:][::-1]
            for label, mask in (("none", 0), ("first", 2), ("last", 1), ("both", 3)):
                best = max(a[x] + b[y] for x, y in product(range(4), repeat=2) if x & mask == y & mask)
                self.assertEqual(result[label], best)
                if mask:
                    self.assertEqual(result[label + "_conflicts"], result["none"] - best)
            self.assertEqual(result["own_first_min"], min(a[0] + b[2], a[1] + b[3]))
            self.assertEqual(result["own_first_max"], max(a[0] + b[2], a[1] + b[3]))

    def test_union_allows_different_guides_for_same_shared_inputs(self):
        bits = dict.fromkeys(product(audit.ARMS, audit.ORDERS, audit.GUIDES), 0)
        bits["standard", "OB", "source"] = bits["once", "BO", "standard"] = 1
        result = audit.score(bits)
        self.assertEqual([result[g]["both"] for g in (*audit.GUIDES, "any")], [1, 1, 0, 2])
        self.assertEqual(result["any"]["n"], 2)


class PublicEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pairs, cls.blocks = audit.inputs()
        cls.added, cls.intact = fake_crossed(cls.pairs, cls.blocks)
        cls.key = next(
            k
            for k, e in cls.added.items()
            if k[-1] == "standard" and not cls.pairs[k[:2]]["distinct"] and e["row"]["verified"]
        )

    def test_preflight_uses_only_closed_sources(self):
        with patch.object(audit, "ledger", wraps=audit.ledger) as reader:
            result = audit.preflight()
        self.assertEqual([c.args[0] for c in reader.call_args_list], list(audit.INPUTS))
        self.assertEqual(result["checks"]["presearch_exits"], 13)
        self.assertEqual(result["checks"]["distinct_pairs"], 22)
        self.assertEqual(result["checks"]["unique_played_histories"], 404)
        self.assertEqual(result["checks"]["varying_state_digest_groups"], 7)
        self.assertEqual(result["work"]["blocks"]["charged"], 761_955_867)
        self.assertEqual(result["work"]["blocks"]["finishes"], 66)

    def test_mixed_check_requires_fixed_schedule_and_avoids_intact_trials(self):
        params = dict(
            max_workers=6,
            plan_sha256=audit.PLAN,
            blocks_sha256=audit.INPUTS["blocks"],
            blocks_manifest=audit.BLOCKS_SEAL,
            orders=["OB", "BO"],
            guides=["standard", "once"],
            trace_order=["source", "standard", "once"],
            h=8000,
            block_ms=4000,
            reserve_with_checks=3_271_988_624,
        )
        with (
            patch.object(audit, "inputs", return_value=(self.pairs, self.blocks)),
            patch.object(audit, "ledger", return_value=(self.added, params, "synthetic")) as reader,
        ):
            result = audit.verify(mixed_only=True)
        reader.assert_called_once_with("mixed-guides")
        self.assertNotIn("recovery", result["work"])
        self.assertNotIn("totals", result)
        with self.assertRaisesRegex(ValueError, "dispatch order"):
            audit.check_schedule(self.blocks, dict(reversed(self.added.items())), params)
        with self.assertRaisesRegex(ValueError, "trace_order"):
            audit.check_schedule(self.blocks, self.added, dict(params, trace_order=["standard", "once", "source"]))

    def test_full_synthetic_grid(self):
        result = audit.audit_cases(self.pairs, self.blocks, self.added, self.intact)
        self.assertEqual(result["checks"]["same_guide_mixed"], 128)
        self.assertEqual(result["checks"]["same_guide_intact"], 128)
        self.assertEqual(result["checks"]["mixed_changed"], 0)
        self.assertEqual(result["checks"]["presearch_exits"], 24)
        self.assertEqual(result["work"]["recovery"]["jobs"], 648)
        self.assertEqual(result["work"]["mixed-guides"]["jobs"], 432)
        self.assertEqual((len(result["pairs"]), len(result["tracks"])), (54, 9))
        for g, totals in result["totals"].items():
            self.assertEqual((totals["n"], totals["OO"], totals["OB"], totals["BO"], totals["BB"]), (108, 0, 52, 14, 0))
            self.assertEqual(result["distinct"][g]["n"], 44)

    def test_equal_guides_must_reproduce_the_whole_search(self):
        altered = self.added.copy()
        altered[self.key] = empty_or_exit(dict(self.added[self.key]["row"]))
        with self.assertRaisesRegex(ValueError, "equivalent search"):
            audit.audit_cases(self.pairs, self.blocks, altered)

    def test_different_guide_can_change_the_result(self):
        key = (*self.key[:-1], "once")
        altered = self.added.copy()
        altered[key] = empty_or_exit(dict(self.added[key]["row"]))
        result = audit.audit_cases(self.pairs, self.blocks, altered)
        self.assertEqual(result["changes"]["once"], {"lost": 1, "gained": 0})
        self.assertEqual(result["checks"]["mixed_changed"], 1)
        self.assertNotIn("totals", result)

    def test_wrong_handoff_or_exposure(self):
        ctx = self.pairs[self.key[:2]]
        for field in ("guide_sha256", "prefix_sha256", "lock_sha256", "actual_changed_ticks", "stream"):
            row = dict(self.added[self.key]["row"])
            row[field] = 0 if isinstance(row[field], int) else "0" * 64
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit.handoff_check(self.key, row, ctx)
        row = deepcopy(self.added[self.key]["row"])
        row["handoff"]["state_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "changed handoff"):
            audit.handoff_check(self.key, row, ctx)

    def test_charge_draw_and_verifier_checks(self):
        ctx = self.pairs[self.key[:2]]
        for section, field in (("row", "draws"), ("row", "ticks"), ("verification", "verification_replay_ticks")):
            entry = deepcopy(self.added[self.key])
            entry[section][field] -= 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit.search_check(self.key, entry, ctx)
        entry = deepcopy(self.added[self.key])
        entry["row"]["path"][0]["draws"] -= 1
        with self.assertRaisesRegex(ValueError, "decision time or draws"):
            audit.search_check(self.key, entry, ctx)

    def test_omitted_jobs_are_never_read_as_failures(self):
        partial = self.added.copy()
        partial.pop(self.key)
        with self.assertRaisesRegex(ValueError, "mixed grid"):
            audit.audit_cases(self.pairs, self.blocks, partial)


if __name__ == "__main__":
    unittest.main()
