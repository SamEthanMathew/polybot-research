"""Input-agnostic strict deadline, work ledger, and case-contract primitives.

No engine, filesystem access, verifier implementation or experiment is provided.
Callers must wire every engine step and verification call through the ledger and
compare real replay observations to the declared manifest before using a case.
"""
from dataclasses import dataclass, field
import re
from typing import Any


class ContractError(ValueError):
    pass


class BudgetExceeded(RuntimeError):
    pass


class DeadlineViolation(RuntimeError):
    pass


def _integer(value: Any, name: str, minimum: int = 0) -> int:
    if type(value) is not int or value < minimum:
        raise ContractError(f'{name} must be an integer >= {minimum}')
    return value


def _string(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ContractError(f'{name} must be a nonempty string')
    return value


def _hash(value: Any, name: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{64}', value):
        raise ContractError(f'{name} must be a lowercase SHA-256 digest')
    return value


def _object(value: Any, name: str) -> dict:
    if not isinstance(value, dict):
        raise ContractError(f'{name} must be an object')
    return value


@dataclass(frozen=True)
class Boundary:
    """Immutable checkpoint state, permitting exact snapshot/restore by value.

    A step's frame is the frame *after* the engine step; checkpoint indices
    count already-crossed checkpoints. All checkpoints are mandatory.
    """
    frame: int
    crossed: int
    finished: bool = False


def strict_step(state: Boundary, next_frame: int, next_crossed: int,
                finished: bool, deadlines: tuple[int, ...], final_limit: int) -> Boundary:
    """Validate one step. Raise without modifying the immutable state on failure."""
    if not isinstance(state, Boundary) or type(state.finished) is not bool or type(finished) is not bool:
        raise ContractError('invalid boundary state or finished flag')
    _integer(state.frame, 'state.frame')
    _integer(state.crossed, 'state.crossed')
    _integer(next_frame, 'next_frame')
    _integer(next_crossed, 'next_crossed')
    _integer(final_limit, 'final_limit')
    if not isinstance(deadlines, tuple) or any(type(d) is not int or d < 0 for d in deadlines):
        raise ContractError('deadlines must be a tuple of nonnegative integers')
    if list(deadlines) != sorted(deadlines):
        raise ContractError('checkpoint deadlines must be nondecreasing')
    if state.finished or next_frame != state.frame + 1:
        raise ContractError('cannot step a finished state or skip a frame')
    if not 0 <= state.crossed <= next_crossed <= len(deadlines):
        raise ContractError('checkpoint count must advance monotonically in range')
    if state.frame > final_limit or (state.crossed < len(deadlines) and state.frame > deadlines[state.crossed]):
        raise DeadlineViolation('initial state already violates a deadline')
    for index in range(state.crossed, next_crossed):
        if next_frame > deadlines[index]:
            raise DeadlineViolation(f'checkpoint {index} crossed late at {next_frame}')
    if next_crossed < len(deadlines) and next_frame > deadlines[next_crossed]:
        raise DeadlineViolation(f'checkpoint {next_crossed} unpassed at {next_frame}')
    if next_frame > final_limit:
        raise DeadlineViolation('final deadline exceeded')
    if finished and next_crossed != len(deadlines):
        raise DeadlineViolation('finished before all required checkpoints')
    return Boundary(next_frame, next_crossed, finished)


@dataclass
class Phase:
    name: str
    reserved: int
    consumed: int = 0


@dataclass
class Ledger:
    """Reserves upper bounds before phases; debits before each engine call.

    Opaque verifier calls have a separate count cap and independently supplied
    timing, not simulated ticks or an assumed frame-equivalent cost.
    """
    tick_cap: int
    verifier_cap: int
    ticks: int = 0
    verifier_calls: int = 0
    phases: list[dict] = field(default_factory=list)
    verifications: list[dict] = field(default_factory=list)
    active: Phase | None = None
    _verify_open: int | None = None
    _verify_reserved: tuple[str, int] | None = None

    def __post_init__(self):
        _integer(self.tick_cap, 'tick_cap')
        _integer(self.verifier_cap, 'verifier_cap')
        if self.ticks or self.verifier_calls or self.phases or self.verifications or self.active or self._verify_open is not None or self._verify_reserved is not None:
            raise ContractError('ledger must start empty')

    def reserve(self, name: str, upper_bound: int) -> None:
        _string(name, 'phase name')
        _integer(upper_bound, 'upper_bound')
        if self.active is not None or self._verify_open is not None:
            raise ContractError('an operation is already active')
        if self.ticks + upper_bound > self.tick_cap:
            raise BudgetExceeded('phase reservation exceeds tick cap')
        self.active = Phase(name, upper_bound)

    def debit_step(self) -> None:
        if self.active is None:
            raise ContractError('reserve a phase before each metered step')
        if self.active.consumed >= self.active.reserved:
            raise BudgetExceeded('phase reservation exhausted')
        # Debit before the engine call. A failed call remains conservatively charged.
        self.active.consumed += 1
        self.ticks += 1

    def close_phase(self, status: str) -> None:
        _string(status, 'phase status')
        if self.active is None:
            raise ContractError('no phase is active')
        self.phases.append({'name': self.active.name, 'reserved': self.active.reserved,
                            'ticks': self.active.consumed, 'status': status})
        self.active = None

    def reserve_verification(self, name: str, input_frames: int) -> None:
        _string(name, 'verification name')
        _integer(input_frames, 'input_frames', 1)
        if self.active is not None or self._verify_open is not None or self._verify_reserved is not None:
            raise ContractError('an operation or verifier reservation is already active')
        if self.verifier_calls >= self.verifier_cap:
            raise BudgetExceeded('verifier call cap exhausted')
        self._verify_reserved = (name, input_frames)

    def cancel_verification(self) -> None:
        if self.active is not None or self._verify_reserved is None:
            raise ContractError('no idle verifier reservation')
        self._verify_reserved = None

    def start_verification(self) -> int:
        if self.active is not None or self._verify_open is not None or self._verify_reserved is None:
            raise ContractError('reserve a verifier call before starting it')
        name, input_frames = self._verify_reserved
        self._verify_reserved = None
        self.verifier_calls += 1
        self.verifications.append({'name': name, 'input_frames': input_frames, 'status': 'started',
                                   'cpu_us': None, 'wall_us': None})
        self._verify_open = len(self.verifications) - 1
        return self._verify_open

    def finish_verification(self, token: int, status: str, cpu_us: int, wall_us: int) -> None:
        _string(status, 'verification status')
        _integer(cpu_us, 'cpu_us')
        _integer(wall_us, 'wall_us')
        if type(token) is not int or token != self._verify_open:
            raise ContractError('unknown or closed verifier token')
        self.verifications[token].update(status=status, cpu_us=cpu_us, wall_us=wall_us)
        self._verify_open = None


def validate_manifest(case: dict) -> None:
    """Validate structural metadata only; it does not verify actual input bytes."""
    case = _object(case, 'case')
    for name in ('case_id', 'track_id', 'source_id', 'source_plan', 'state_encoding'):
        _string(case.get(name), name)
    for name in ('game_sha256', 'track_sha256', 'runtime_sha256', 'source_sha256',
                 'prefix_sha256', 'state_sha256', 'incumbent_sha256', 'reference_sha256'):
        _hash(case.get(name), name)
    assets = _object(case.get('asset_sha256'), 'asset_sha256')
    if not assets:
        raise ContractError('asset_sha256 must name every relevant runtime asset')
    for name, digest in assets.items():
        _string(name, 'asset name')
        _hash(digest, f'asset {name}')
    _integer(case.get('seed'), 'seed')
    cutoff = _integer(case.get('cutoff_frame'), 'cutoff_frame', 1)
    finish = _integer(case.get('incumbent_finish'), 'incumbent_finish', cutoff + 1)
    final = _integer(case.get('final_limit'), 'final_limit', cutoff + 1)
    if finish > final:
        raise ContractError('incumbent finish exceeds final limit')
    deadlines = case.get('checkpoint_deadlines')
    if not isinstance(deadlines, list) or not deadlines:
        raise ContractError('checkpoint_deadlines must be a nonempty list')
    for d in deadlines:
        _integer(d, 'checkpoint deadline', 1)
    if deadlines != sorted(deadlines) or deadlines[-1] > final:
        raise ContractError('deadlines must be ordered and not exceed final limit')
    cost = _object(case.get('incumbent_acquisition'), 'incumbent_acquisition')
    _string(cost.get('provenance'), 'incumbent acquisition provenance')
    for key in ('measured_ticks', 'verifier_calls'):
        if key not in cost:
            raise ContractError(f'acquisition {key} must be specified, even if unknown')
        if cost.get(key) is not None:
            _integer(cost[key], key)
    donor = _object(case.get('donor'), 'donor')
    if type(donor.get('available')) is not bool:
        raise ContractError('donor.available must be boolean')
    if donor['available']:
        for key in ('source_id', 'track_id', 'provenance', 'alignment'):
            _string(donor.get(key), f'donor.{key}')
        _hash(donor.get('input_sha256'), 'donor.input_sha256')
        _integer(donor.get('seed'), 'donor.seed')
        _integer(donor.get('frames'), 'donor.frames', cutoff + 3000)
        if donor['track_id'] != case['track_id'] or donor['alignment'] != 'absolute':
            raise ContractError('donor must use the same track and absolute frame alignment')
        if donor.get('independent') not in ('yes', 'no', 'unknown'):
            raise ContractError('donor.independent must be yes, no or unknown')
        for key in ('measured_ticks', 'verifier_calls'):
            if key not in donor:
                raise ContractError(f'donor {key} must be specified, even if unknown')
            if donor.get(key) is not None:
                _integer(donor[key], f'donor.{key}')
    elif any(k in donor for k in ('input_sha256', 'seed', 'independent')):
        raise ContractError('unavailable donor cannot supply a transcript or generation claim')


def validate_replay(case: dict, observed: dict) -> None:
    """Compare independent replay observations; caller must actually perform them."""
    validate_manifest(case)
    observed = _object(observed, 'observed')
    for key in ('game_sha256', 'track_sha256', 'runtime_sha256', 'source_sha256', 'prefix_sha256',
                'state_sha256', 'incumbent_sha256', 'reference_sha256', 'asset_sha256'):
        if observed.get(key) != case[key]:
            raise ContractError(f'replay {key} does not match manifest')
    if observed.get('incumbent_prefix_sha256') != case['prefix_sha256']:
        raise ContractError('incumbent does not share receiver prefix')
    _integer(observed.get('cutoff_frame'), 'observed.cutoff_frame', 1)
    _integer(observed.get('finish_frame'), 'observed.finish_frame', 1)
    if observed['cutoff_frame'] != case['cutoff_frame'] or observed['finish_frame'] != case['incumbent_finish']:
        raise ContractError('replay frame mismatch')
    if observed.get('fresh_process') is not True or observed.get('game_verified') is not True:
        raise ContractError('fresh process and game verification are required')
    crossings = observed.get('checkpoint_crossings')
    deadlines = case['checkpoint_deadlines']
    if not isinstance(crossings, list) or len(crossings) != len(deadlines):
        raise ContractError('replay must provide every checkpoint crossing')
    for frame, deadline in zip(crossings, deadlines):
        _integer(frame, 'checkpoint crossing', 1)
        if frame > deadline or frame > case['incumbent_finish']:
            raise DeadlineViolation('incumbent crosses a checkpoint too late')
    if crossings != sorted(crossings):
        raise ContractError('checkpoint crossings must be ordered')
    cutoff_crossed = _integer(observed.get('cutoff_crossed'), 'cutoff_crossed')
    expected_crossed = sum(frame <= case['cutoff_frame'] for frame in crossings)
    if cutoff_crossed != expected_crossed:
        raise ContractError('cutoff checkpoint count does not match crossing frames')
    if cutoff_crossed < len(deadlines) and case['cutoff_frame'] > deadlines[cutoff_crossed]:
        raise DeadlineViolation('prefix misses a checkpoint deadline')


def validate_donor_observation(case: dict, observed: dict) -> None:
    """Match a supplied donor's observed identity, length and bytes to its contract.

    This cannot establish historical independence or whether the donor is useful.
    """
    validate_manifest(case)
    donor = case['donor']
    if not donor['available']:
        raise ContractError('case does not supply a donor')
    observed = _object(observed, 'observed donor')
    _integer(observed.get('frames'), 'observed donor.frames', 1)
    for key in ('source_id', 'track_id', 'input_sha256', 'frames'):
        if observed.get(key) != donor[key]:
            raise ContractError(f'observed donor {key} does not match manifest')
