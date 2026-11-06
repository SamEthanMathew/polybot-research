"""Fixtures for the seed-held-out ranker repeat: the split, the declared rule and frozen-ranker loading."""

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

torch = pytest.importorskip("torch")
spec = importlib.util.spec_from_file_location(
    "phase4_seed_heldout", Path(__file__).resolve().parent.parent / "tools" / "phase4_seed_heldout.py")
heldout = importlib.util.module_from_spec(spec)
sys.modules["phase4_seed_heldout"] = heldout
spec.loader.exec_module(heldout)


def fits(gain_state, hit_state=0.5):
    """All 90 fits; state-free always has hit 0.4 and gain 10. ``gain_state`` maps a fold to the state model's gain."""
    return [{"fold": fold, "size": size, "state": state, "seed": seed,
             "hit_rate": hit_state if state else 0.4, "median_gain_ms": gain_state(fold) if state else 10.0}
            for fold in heldout.FOLDS for size in heldout.capacity.SIZES for state in (True, False)
            for seed in heldout.MODEL_SEEDS]


def test_held_out_seed_is_only_in_test():
    worker = np.array([0, 13, 14, 15, 0, 15])
    seed = np.array([8, 8, 8, 8, 9, 9])
    groups = heldout.fold_groups(worker, seed, 9)
    assert groups.tolist() == [heldout.TRAIN, heldout.TRAIN, heldout.VALIDATION, heldout.VALIDATION,
                               heldout.TEST, heldout.TEST]
    assert groups.tolist() == [0, 0, 10, 10, 12, 12]  # what capacity.run reads as train, validation, test


def test_state_matters_only_if_every_fold_wins_both_metrics():
    assert heldout.score(fits(lambda fold: 12.0))["state_matters"] is True
    assert heldout.score(fits(lambda fold: 8.0 if fold == 12 else 12.0))["state_matters"] is False
    assert heldout.score(fits(lambda fold: 12.0, hit_state=0.3))["state_matters"] is False
    assert heldout.score(fits(lambda fold: 10.0))["state_matters"] is False  # a tie is not a win


def test_one_size_winning_is_enough():
    rows = fits(lambda fold: 10.0)
    assert heldout.score(rows)["state_matters"] is False  # hit rate wins at every size, gain ties at every size
    for row in rows:
        if row["size"] == "512x3" and row["state"]:
            row["median_gain_ms"] = 12.0
    result = heldout.score(rows)
    assert result["state_matters"] is True
    assert result["sizes"]["512x3"]["state_matters"] is True
    assert result["sizes"]["128x2"]["state_matters"] is False


def test_missing_or_repeated_fit_is_an_error():
    rows = fits(lambda fold: 12.0)
    with pytest.raises(ValueError):
        heldout.score(rows[:-1])
    with pytest.raises(ValueError):
        heldout.score(rows[:-1] + rows[:1])


def write_ranker(path: Path, *, state_free: bool, inputs: int) -> None:
    """A one-layer ranker that scores a candidate by its last input."""
    weight = [[0.0] * (inputs - 1) + [1.0]]
    path.write_text(json.dumps({"state_free": state_free, "input_mean": [0.0] * inputs, "input_std": [1.0] * inputs,
                                "layers": [{"w": weight, "b": [0.0]}]}))


@pytest.mark.parametrize("state_free", [False, True])
def test_frozen_ranker_reproduces_a_perfect_ordering(tmp_path, state_free):
    inputs = heldout.ranker.FEATURE_SIZE + 2
    y = np.tile(np.arange(128, dtype=np.float32), (3, 1))
    X = np.ones((3, 128, inputs), dtype=np.float32)
    X[..., -1] = y
    path = tmp_path / "ranker.json"
    write_ranker(path, state_free=state_free, inputs=inputs)
    assert heldout.frozen_metrics(path, X, y, "cpu")["hit_rate"] == 1.0


def test_capacity_run_trains_on_fold_groups():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(40, 128, heldout.ranker.FEATURE_SIZE + 3)).astype(np.float32)
    y = (X[..., -1] * 50).astype(np.float32)
    worker = np.tile(np.arange(16), 3)[:40]
    seed = np.where(np.arange(40) < 30, 8, 9)
    groups = heldout.fold_groups(worker, seed, 9)
    result = heldout.capacity.run(X, y, groups, size="128x2", state=False, seed=0, device="cpu", max_epochs=2)
    assert result["hit_rate"] >= 0.5
