"""Statistics for the fixed same-row penalty comparison in extension/protocol.md.

Inputs are retained time differences in ms (Standard minus comparator).
There is no file access. Only the whole-track sign test determines the transfer
decision. Every interval is a 95% percentile interval, including ties.
"""

import itertools
import math
import statistics
from collections.abc import Mapping
from numbers import Integral, Real

import numpy as np

TRACKS = (
    "desert-2", "desert-3", "desert-4", "desert-5",
    "summer-1", "summer-2", "summer-3", "summer-6",
    "winter-1", "winter-2", "winter-4",
)
REPLICATES = 5
RESAMPLES = 20_000
SEED = 0


def _interval(samples):
    return np.percentile(samples, [2.5, 97.5], axis=0, method="linear").tolist()


def dev_interval(matrix):
    """Five development tracks by five ordered seed labels (7–11), descriptive only.

    Each cell already averages the paired differences for that track and seed.
    Resampling the five column means preserves the same seed draw on every track.
    """
    data = np.asarray(matrix, dtype=object)
    if data.shape != (5, 5) or not all(
        isinstance(x, Real) and not isinstance(x, bool) and math.isfinite(x) for x in data.flat
    ):
        raise ValueError("Expected five tracks by five seeds of finite mean differences")
    means = data.astype(float).mean(axis=0)
    indices = np.random.default_rng(SEED).integers(5, size=(RESAMPLES, 5))
    return dict(mean_ms=float(means.mean()), seed_means_ms=means.tolist(),
                ci95_ms=_interval(means[indices].mean(axis=1)))


def _sign_flip(sums):
    # Every track contributes five pairs. All signed means share denominator 55.
    observed = abs(sum(sums))
    extreme = 0
    for signs in itertools.product((-1, 1), repeat=len(sums)):
        signed = sum(s * total for s, total in zip(signs, sums, strict=True))
        extreme += abs(signed) >= observed
    assignments = 2 ** len(sums)
    nonzero = sum(x != 0 for x in sums)
    return dict(extreme=extreme, assignments=assignments, p=extreme / assignments,
                nonzero_tracks=nonzero, minimum_p=2 / 2**nonzero if nonzero else 1.0)


def _counts(values):
    return dict(wins=sum(x > 0 for x in values), ties=values.count(0), losses=sum(x < 0 for x in values))


def _intervals(samples):
    """Rows are bootstrap draws, each containing 11 tracks of five pairs."""
    return dict(mean=_interval(samples.mean(axis=(1, 2))),
                median=_interval(np.median(samples, axis=(1, 2))),
                median_track=_interval(np.median(samples.mean(axis=2), axis=1)))


def transfer_stats(differences):
    """Summarise the complete transfer panel in protocol order, ignoring mapping order.

    Pass one list of five integer differences per track, ordered by replicate.
    Positive differences are Relaxed wins. The median is over 55 pairs and
    median_track is over 11 track means. Each resampling scheme restarts the
    default NumPy generator at zero. Within-track draws are indexed in
    (resample, track, replicate) order. Whole-track draws retain all five pairs.
    """
    if not isinstance(differences, Mapping) or set(differences) != set(TRACKS):
        raise ValueError("Expected all eleven protocol tracks exactly once")
    rows = []
    for track in TRACKS:
        values = np.asarray(differences[track], dtype=object)
        if values.shape != (REPLICATES,) or not all(
            isinstance(x, Integral) and not isinstance(x, bool) for x in values
        ):
            raise ValueError(f"Expected five integer paired differences for {track}")
        rows.append([int(x) for x in values])

    pairs = list(itertools.chain.from_iterable(rows))
    sums = [sum(row) for row in rows]
    total = sum(sums)
    test = _sign_flip(sums)
    decision = "unresolved"
    if test["p"] < .05:
        decision = "advantage" if total > 0 else "reversal"
    leave_out = {track: (total - value) / (len(pairs) - REPLICATES)
                 for track, value in zip(TRACKS, sums, strict=True)}

    # Floating point is used for the descriptive bootstrap only. Keep the test
    # above in Python integers, even for fractional track means or cancellations.
    data = np.asarray(rows, dtype=float)
    indices = np.random.default_rng(SEED).integers(REPLICATES, size=(RESAMPLES, *data.shape))
    within = data[np.arange(len(TRACKS))[:, None], indices]
    mean_bounds = _interval(within.mean(axis=2))
    median_bounds = _interval(np.median(within, axis=2))
    tracks = {}
    for i, track in enumerate(TRACKS):
        tracks[track] = dict(differences_ms=rows[i], mean_ms=sums[i] / REPLICATES,
                             median_ms=statistics.median(rows[i]), **_counts(rows[i]),
                             mean_ci95_ms=[bound[i] for bound in mean_bounds],
                             median_ci95_ms=[bound[i] for bound in median_bounds])
    blocks = np.random.default_rng(SEED).integers(len(TRACKS), size=(RESAMPLES, len(TRACKS)))
    return dict(
        tracks=tracks, pairs=len(pairs), sum_ms=total, mean_ms=total / len(pairs),
        median_ms=statistics.median(pairs), median_track_ms=statistics.median(sums) / REPLICATES,
        **_counts(pairs), **{"track_" + k: v for k, v in _counts(sums).items()},
        sign_flip=test, decision=decision,
        leave_one_out_ms=leave_out, leave_one_out_range_ms=[min(leave_out.values()), max(leave_out.values())],
        within_track_ci95_ms=_intervals(within), whole_track_ci95_ms=_intervals(data[blocks]),
        bootstrap=dict(seed=SEED, resamples=RESAMPLES),
    )
