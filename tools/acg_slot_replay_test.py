"""Numerical consistency and negative checks. No worker or private inputs."""

import unittest
from copy import deepcopy
from unittest.mock import patch

if __package__:
    from . import acg_slot_replay_plan as plan
    from . import acg_slot_replay_verify as check
else:
    import acg_slot_replay_plan as plan
    import acg_slot_replay_verify as check


class NumericalChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first, cls.short, cls.original, cls.prior = plan.schedules()

    def test_schedule(self):
        self.assertEqual((len(self.first), len(self.short)), (156, 40))
        self.assertEqual(len({j[:3] for j in self.short}), 5)
        self.assertEqual(len({j[3:] for j in self.short}), 8)
        self.assertEqual(sum(plan.MAXIMUM.values()) + 1_709_158 + 1_712_139 + 1_696_448, 550_835_527)
        self.assertLess(550_835_527, 650_000_000)
        with patch.dict(plan.MAXIMUM, miss=100):
            with self.assertRaises(ValueError):
                plan.schedules()

    def test_disjoint_exits_and_expiry_offsets(self):
        missed = [self.prior[j[:6]] for j in self.first if j[-1] == "miss"]
        offsets = [o["stops"][0]["at"] - (o["b"] + 8000) for o in missed]
        self.assertEqual(sum(d < 1000 for d in offsets), 40)
        self.assertEqual(sum(d > 1000 for d in offsets), 100)
        self.assertEqual([d for d, r in zip(offsets, missed, strict=True) if r["b"] == 2000], [2729] * 4)
        early = [self.prior[j[:6]] for j in self.first if j[-1] == "early"]
        self.assertEqual(sum(r["initial"]["at"] < r["b"] + 8000 for r in early), 6)
        self.assertEqual([r["initial"]["at"] for r in early if r["b"] == 2000], [9624])

    def test_deadline_validation(self):
        for r in self.prior.values():
            reference = check.REFERENCE[r["track"]][1]
            for instant in [r["initial"], *r["stops"]]:
                check.validate_instant(instant, reference)
                with self.assertRaises(ValueError):
                    check.validate_instant(dict(instant, late=not instant["late"]), reference)
                with self.assertRaises(ValueError):
                    check.validate_instant(dict(instant, cutoff=instant["cutoff"] + 1), reference)

    def test_legacy_crossing_escape(self):
        self.assertEqual(check.check_crossings([{"cp": 0, "frame": 3001}], 0, 1000, 3001, [1000]), 1)
        self.assertEqual(check.check_crossings([{"cp": 0, "frame": 3000}], 0, 1000, 3001, [1000]), 0)
        with self.assertRaises(ValueError):
            check.check_crossings([{"cp": 1, "frame": 3001}], 0, 1000, 3001, [1000, 1400])

    def _fixture(self):
        """Construct a synthetic numerical example on a known handoff."""
        key = ("summer-5", 7, 1, "once", 8000, "exchange")
        old, prior = self.original[key], self.prior[key]
        at, horizon, n = old["prefix_ticks"], 1000, 129
        initial, expiry = prior["initial"], prior["stops"][0]
        delta = expiry["at"] - at
        info = {k: old[k] for k in ("b", "stream", "base_ms", "prefix_sha256", "lock_sha256", "draws")}
        info.update(stop=at, reference_crossings=check.REFERENCE[key[0]][1])
        start = dict(initial=initial, release=old["release"], crossings=[], body_sha256="a" * 64)
        pool = dict(
            executed_count=100,
            planned_count=119,
            slots=n,
            template_ticks=min(delta, horizon),
            unchanged_planned=4,
            unchanged_executed=14,
            tail_only=10,
            finite=0,
            winner=-1,
            tied_minima=0,
            endpoint_expiries=0,
            pool_sha256="b" * 64,
        )
        state = dict(repeated=n - 1, different_padding=0, payload_sha256="c" * 64)
        row = dict(
            info=info,
            start=start,
            pool=pool,
            state_check=state,
            prefix_steps=at * n,
            direct_steps=0,
            rollout_steps=delta * n,
            original_first_charge=delta * n,
            final_draws=prior["draws"],
            ticks=old["base_ms"] + (at + delta) * n,
            cpu_us=1,
            wall_ms=1,
        )
        bins = [dict(expiry, finish=False, finite=False)]
        return key, old, prior, row, bins

    def test_fresh_prefix_charges_and_diversity(self):
        key, old, prior, row, bins = self._fixture()

        def verify(candidate, ends=bins):
            check.first_record(key + ("miss",), candidate, ends, old, prior, 2, None)

        verify(row)
        for field in ("ticks", "prefix_steps", "rollout_steps", "final_draws", "direct_steps"):
            with self.assertRaises(ValueError):
                verify(dict(row, **{field: row[field] + 1}))
        for field in ("tail_only", "template_ticks", "winner", "endpoint_expiries"):
            changed = deepcopy(row)
            changed["pool"][field] += 1
            with self.assertRaises(ValueError):
                verify(changed)
        with self.assertRaises(ValueError):
            verify(row, [dict(bins[0], cp=1)])

    def test_short_final_pool_and_negative_comparisons(self):
        key, old, prior, row, _ = self._fixture()
        at = old["prefix_ticks"]
        events = [dict(index=i, frame=9624, cp=0, deadline=9623) for i in range(129)]
        path = [dict(old["path"][0], finite=0, expired_at_horizon=0, finite_expired=0)]
        archive = dict(
            old,
            path=path,
            final_pool=events,
            cutoff="legacy",
            playback_end_cp=0,
            committed_crossings=[],
            playback_end_state_sha256="d" * 64,
        )
        fresh = dict(a=at, slots=129, winner=-1, pool_sha256=row["pool"]["pool_sha256"], ticks=129 * 9624)
        selected = dict(end_frame=at, finish=False, body_sha256="b" * 64, crossings=0)
        scalar = dict(
            start=row["start"],
            info=row["info"],
            path=path,
            terminal="no_candidate",
            end_frame=at,
            finish_ms=None,
            input_sha256=None,
            committed_crossings=[],
            playback_end_state_sha256="d" * 64,
            empty_pool_sha256=check.empty_digest(events),
            release_payload_sha256="e" * 64,
            final_payload_sha256="b" * 64,
            selected=selected,
            fresh=fresh,
            cpu_us=1,
            wall_ms=1,
            pools=[row["pool"]],
            search_ticks=prior["ticks"],
            ticks=prior["ticks"] + at + fresh["ticks"],
        )

        def verify(candidate):
            check.short_record(key + ("legacy",), candidate, archive, 2, None)

        verify(scalar)
        for field in ("ticks", "winner", "slots", "a"):
            changed = deepcopy(scalar)
            changed["fresh"][field] += 1
            with self.assertRaises(ValueError):
                verify(changed)
        with self.assertRaises(ValueError):
            verify(dict(scalar, empty_pool_sha256=check.empty_digest(events[:-1])))
        with self.assertRaises(ValueError):
            verify(dict(scalar, selected=dict(selected, finish=True)))


if __name__ == "__main__":
    unittest.main()
