"""Metric fixtures for the P4a capacity check."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("torch")
spec = importlib.util.spec_from_file_location(
    "phase4_capacity", Path(__file__).resolve().parent.parent / "tools" / "phase4_capacity.py")
capacity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capacity)


def test_perfect_ranker_always_hits_and_gains():
    y = np.tile(np.arange(128, dtype=float), (4, 1))
    result = capacity.segment_metrics(y.copy(), y, np.random.default_rng(0))
    assert result["hit_rate"] == 1.0
    assert result["median_gain_ms"] > 0


def test_inverted_ranker_never_hits():
    y = np.tile(np.arange(128, dtype=float), (4, 1))
    result = capacity.segment_metrics(-y, y, np.random.default_rng(0))
    assert result["hit_rate"] == 0.0
    assert result["median_gain_ms"] < 0
