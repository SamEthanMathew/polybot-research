"""Item 10 allocation gate (tools/score_alloc.py) on deterministic fixtures."""

import importlib.util
import itertools
import json
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_alloc", ROOT / "tools" / "score_alloc.py")
sa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sa)


def test_expected_best_matches_enumeration():
    x = np.array([5.0, 0.0, 2.0, 7.0, 1.0])
    for k in range(1, 6):
        brute = np.mean([max(c) for c in itertools.combinations(x, k)])
        assert sa.expected_best(x, k) == pytest.approx(brute)


def test_proportional_respects_bounds_and_total():
    w = {0: 100.0, 1: 1.0, 2: 1.0, 3: 1.0}
    alloc = sa.proportional(w, 4 * 64)
    assert sum(alloc.values()) == 256
    assert alloc[0] == 128 and all(16 <= alloc[i] <= 128 for i in alloc)
    alloc = sa.proportional({i: 1.0 for i in range(5)}, 5 * 64)
    assert set(alloc.values()) == {64}


def test_oracle_moves_budget_to_where_gain_grows():
    ks = np.arange(1, 129)
    G = {0: np.log1p(ks) * 10.0, 1: np.zeros(128), 2: np.zeros(128)}
    out = sa.score(G, {0: 0.9, 1: 0.05, 2: 0.05})
    assert out["alloc_oracle"][0] == 128 and out["oracle_gain"] > 0
    assert out["sigma_gain"] == pytest.approx(out["oracle_gain"])
    assert out["pass"] is (out["oracle_gain"] >= 8.2)
    flat = {i: np.full(128, 3.0) for i in range(3)}
    out = sa.score(flat, {0: 0.5, 1: 0.3, 2: 0.2})
    assert out["oracle_gain"] == pytest.approx(0) and out["pass"] is False


def test_curves_and_weights_from_logs(tmp_path):
    d = tmp_path / "logs"
    d.mkdir()
    cands = [[[], 100.0]] + [[["op"], 100.0 - (c % 4)] for c in range(128)]
    lines = [{"s0": 0, "candidates": cands}, {"s0": 1000, "candidates": [[[], None]] + cands[1:]},
             {"s0": 1500, "candidates": cands}]
    (d / "worker-0.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    G, counts = sa.curves([d], range(1, 129))
    assert counts == {0: 1} and G[0][-1] == pytest.approx(3.0)
    profile = {"columns": ["kind", "mode", "changed", "end", "finished", "delta_ms"],
               "points": [{"t": 100, "rows": [["edit", "aligned", 1, 101, 1, -3], ["edit", "aligned", 1, 101, 1, 5],
                                               ["edit", "open", 1, 101, 1, -3], ["edit", "aligned", 0, 101, 1, -9]]}]}
    w = sa.sensitivity_weights(profile, [0, 1])
    assert w[0] == pytest.approx((1 + 1) / (2 + 2)) and w[1] == pytest.approx(0.5)
