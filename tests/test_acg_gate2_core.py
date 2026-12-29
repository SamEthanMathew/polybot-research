"""Synthetic contract tests: no private data, engine, or automated runs."""
import unittest

from tools.acg_gate2_core import (Boundary, BudgetExceeded, ContractError, DeadlineViolation,
                                  Ledger, strict_step, validate_donor_observation, validate_manifest, validate_replay)


def case_and_observation():
    h = lambda x: x * 64
    case = dict(case_id='case', track_id='track', source_id='source', source_plan='plan',
                state_encoding='normalized-v1', game_sha256=h('a'), track_sha256=h('b'),
                prefix_sha256=h('c'), state_sha256=h('d'), incumbent_sha256=h('e'),
                reference_sha256=h('f'), runtime_sha256=h('0'), source_sha256=h('1'),
                asset_sha256={'physics.wasm': h('2')}, seed=12, cutoff_frame=2, incumbent_finish=5,
                final_limit=5, checkpoint_deadlines=[2, 4, 5],
                incumbent_acquisition=dict(provenance='source', measured_ticks=None, verifier_calls=None),
                donor=dict(available=False))
    observed = {k: case[k] for k in ('game_sha256', 'track_sha256', 'prefix_sha256', 'runtime_sha256',
                                    'source_sha256', 'asset_sha256', 'state_sha256', 'incumbent_sha256',
                                    'reference_sha256', 'cutoff_frame')}
    observed.update(incumbent_prefix_sha256=case['prefix_sha256'], finish_frame=5,
                    checkpoint_crossings=[2, 4, 5], cutoff_crossed=1,
                    fresh_process=True, game_verified=True)
    return case, observed


class StrictBoundaryTests(unittest.TestCase):
    def test_crossing_before_and_at_deadline(self):
        self.assertEqual(strict_step(Boundary(0, 0), 1, 1, False, (2,), 3), Boundary(1, 1))
        self.assertEqual(strict_step(Boundary(1, 0), 2, 1, False, (2,), 3), Boundary(2, 1))

    def test_late_crossing_never_escapes_because_index_advanced(self):
        with self.assertRaises(DeadlineViolation):
            strict_step(Boundary(2, 0), 3, 1, False, (2,), 4)

    def test_unpassed_deadline(self):
        with self.assertRaises(DeadlineViolation):
            strict_step(Boundary(2, 0), 3, 0, False, (2,), 4)

    def test_multiple_crossings_check_every_deadline(self):
        self.assertEqual(strict_step(Boundary(1, 0), 2, 2, False, (2, 3), 4), Boundary(2, 2))
        with self.assertRaises(DeadlineViolation):
            strict_step(Boundary(2, 0), 3, 2, False, (2, 4), 4)

    def test_finish_and_crossing_same_step(self):
        self.assertEqual(strict_step(Boundary(1, 0), 2, 1, True, (2,), 2), Boundary(2, 1, True))
        with self.assertRaises(DeadlineViolation):
            strict_step(Boundary(2, 0), 3, 1, True, (2,), 3)
        with self.assertRaises(DeadlineViolation):
            strict_step(Boundary(1, 0), 2, 0, True, (2,), 2)

    def test_final_frame_inclusive(self):
        self.assertEqual(strict_step(Boundary(1, 1), 2, 1, True, (1,), 2), Boundary(2, 1, True))
        with self.assertRaises(DeadlineViolation):
            strict_step(Boundary(2, 1), 3, 1, True, (1,), 2)

    def test_already_invalid_and_finished_states(self):
        with self.assertRaises(DeadlineViolation):
            strict_step(Boundary(3, 0), 4, 1, False, (2,), 5)
        with self.assertRaises(ContractError):
            strict_step(Boundary(2, 1, True), 3, 1, True, (2,), 3)

    def test_snapshot_restore_and_frame_guards(self):
        snapshot = Boundary(1, 0)
        a = strict_step(snapshot, 2, 1, True, (2,), 3)
        self.assertEqual(a, strict_step(snapshot, 2, 1, True, (2,), 3))
        self.assertEqual(snapshot, Boundary(1, 0))
        with self.assertRaises(ContractError):
            strict_step(snapshot, 3, 1, True, (3,), 3)
        with self.assertRaises(ContractError):
            strict_step(Boundary(1, 1), 2, 0, False, (2,), 3)


class LedgerTests(unittest.TestCase):
    def test_reserve_before_ticks_and_never_cross_cap(self):
        ledger = Ledger(3, 0)
        with self.assertRaises(ContractError):
            ledger.debit_step()
        with self.assertRaises(BudgetExceeded):
            ledger.reserve('too big', 4)
        ledger.reserve('candidate', 2)
        ledger.debit_step(); ledger.debit_step()
        with self.assertRaises(BudgetExceeded):
            ledger.debit_step()
        ledger.close_phase('budget')
        self.assertEqual((ledger.ticks, ledger.phases[0]['ticks']), (2, 2))
        ledger.reserve('replay', 1); ledger.debit_step(); ledger.close_phase('ok')
        with self.assertRaises(BudgetExceeded):
            ledger.reserve('cannot start', 1)

    def test_zero_work_interruption_and_release_of_unused_reservation(self):
        ledger = Ledger(5, 0)
        ledger.reserve('interrupted', 5); ledger.debit_step(); ledger.close_phase('exception')
        ledger.reserve('next', 4); ledger.close_phase('zero action')
        self.assertEqual(ledger.ticks, 1)
        self.assertEqual(ledger.phases[0]['status'], 'exception')

    def test_verifier_reserved_before_replay_and_opaque_work_separate(self):
        ledger = Ledger(10, 1)
        ledger.reserve_verification('candidate', 5)
        ledger.reserve('fresh replay', 5)
        for _ in range(5): ledger.debit_step()
        ledger.close_phase('ok')
        token = ledger.start_verification()
        ledger.finish_verification(token, 'verified', cpu_us=40, wall_us=60)
        self.assertEqual(ledger.ticks, 5)
        self.assertEqual(ledger.verifications[0]['input_frames'], 5)
        self.assertEqual(ledger.verifier_calls, 1)
        with self.assertRaises(BudgetExceeded): ledger.reserve_verification('again', 5)
        with self.assertRaises(ContractError): ledger.finish_verification(token, 'again', 1, 1)

    def test_verifier_cancel_and_failure_are_explicit(self):
        ledger = Ledger(1, 1)
        ledger.reserve_verification('unused', 2); ledger.cancel_verification()
        ledger.reserve_verification('failure', 2)
        token = ledger.start_verification()
        ledger.finish_verification(token, 'exception', 4, 5)
        self.assertEqual(ledger.verifier_calls, 1)
        self.assertEqual(ledger.verifications[0]['status'], 'exception')
        with self.assertRaises(BudgetExceeded): ledger.reserve_verification('again', 2)


class InputContractTests(unittest.TestCase):
    def test_valid_unknown_cost_and_no_donor(self):
        case, observed = case_and_observation()
        validate_manifest(case); validate_replay(case, observed)

    def test_available_donor_requires_provenance_and_explicit_cost(self):
        case, _ = case_and_observation()
        case['donor'] = dict(available=True, source_id='donor', track_id='track', frames=3002,
                             provenance='generator', alignment='absolute', input_sha256='a'*64,
                             seed=4, independent='unknown', measured_ticks=None,
                             verifier_calls=None)
        validate_manifest(case)
        observed = {k: case['donor'][k] for k in ('source_id', 'track_id', 'input_sha256', 'frames')}
        validate_donor_observation(case, observed)
        observed['input_sha256'] = 'b'*64
        with self.assertRaises(ContractError): validate_donor_observation(case, observed)
        del case['donor']['measured_ticks']
        with self.assertRaises(ContractError): validate_manifest(case)

    def test_false_independence_or_bad_hash_not_silently_accepted(self):
        case, _ = case_and_observation(); case['prefix_sha256'] = 'BAD'
        with self.assertRaises(ContractError): validate_manifest(case)
        case, _ = case_and_observation(); case['donor'] = dict(available=False, independent='yes')
        with self.assertRaises(ContractError): validate_manifest(case)

    def test_replay_checks_prefix_state_reference_and_verification(self):
        for key in ('prefix_sha256', 'state_sha256', 'reference_sha256', 'incumbent_prefix_sha256'):
            case, observed = case_and_observation(); observed[key] = '0'*64
            with self.subTest(key=key), self.assertRaises(ContractError): validate_replay(case, observed)
        case, observed = case_and_observation(); observed['fresh_process'] = False
        with self.assertRaises(ContractError): validate_replay(case, observed)
        observed['fresh_process'] = True; observed['game_verified'] = False
        with self.assertRaises(ContractError): validate_replay(case, observed)

    def test_late_crossing_and_invalid_cutoff_are_not_eligible(self):
        case, observed = case_and_observation(); observed['checkpoint_crossings'] = [2, 5, 5]
        with self.assertRaises(DeadlineViolation): validate_replay(case, observed)
        case, observed = case_and_observation(); observed['cutoff_crossed'] = 0
        with self.assertRaises(ContractError): validate_replay(case, observed)


if __name__ == '__main__':
    unittest.main()
