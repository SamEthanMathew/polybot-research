"""Exercise ACG table reconstruction without access to the game or recordings."""

import importlib.util
import itertools
import math
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("acg_evidence", ROOT / "tools/acg_evidence.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
ARCHIVE = ROOT / "results/research/acg2027"


def test_conditional_signed_rank():
    # Nonzero absolute values have midranks 1, 2.5, 2.5, 4. The original exact-mode
    # approximation uses P(U <= 3) for ranks 1..4. Direct sign flips give 8/16.
    d = [1, 2, -2, 3, 0]
    ranks = (1, 2.5, 2.5, 4)
    sums = [sum(x * s for x, s in zip(ranks, signs, strict=True)) for signs in itertools.product((-1, 1), repeat=4)]
    exact = sum(abs(t) >= 5 for t in sums) / 16
    assert m.signed_rank(d) == (0.625, exact)
    assert m.signed_rank([-x for x in d]) == m.signed_rank(d)
    assert m.signed_rank([0, 0]) == (1, 1)
    assert m.signed_rank([0, 1, 1, 2, -1, 2]) == (0.1875, 0.25)
    assert m.signed_rank(list(range(1, 26))) == (2**-24, 2**-24)


def test_bootstrap_and_counts():
    row = m.paired([1, 2, -2, 0, 0])
    assert (row["wins"], row["ties"], row["losses"]) == (2, 2, 1)
    assert row["median_ms"] == 0
    assert (row["ci_lo_ms"], row["ci_hi_ms"]) == (-2, 2)
    assert row == m.paired([1, 2, -2, 0, 0])


def test_sign_flip_and_holm():
    assert m.sign_flip([1, 2, 3, 4, 5]) == 2/32
    assert m.sign_flip([1, 2, 3, 4, 0]) == 2/16
    assert m.sign_flip([3, -3, 4, -4, 0]) == 1
    assert m.holm([0.04, 0.01, 0.03]) == pytest.approx([0.06, 0.03, 0.06])
    assert m.holm([0.9, 0.9]) == [1, 1]


def test_unpaired_permutation_keeps_tie_multiplicity():
    # For each block the distribution of (sum(ref) - sum(test)) is
    # [-2, -2, 0, 0, 2, 2]. Twelve of 36 joint allocations sum to zero.
    blocks = [([1, 2], [2, 3]), ([2, 2], [1, 3])]
    row = m.unpaired(blocks)
    assert row == {"perm_p": 24/36, "superiority": 5.5/8, "min_wins": 2, "max_wins": 3}
    swapped = m.unpaired([(b, a) for a, b in blocks])
    assert swapped["perm_p"] == row["perm_p"]
    assert swapped["superiority"] == 1 - row["superiority"]
    assert m.unpaired([([0]*5, [1]*5)]*5)["perm_p"] == 2 / (math.comb(10, 5)**5)
    assert m.unpaired([([9]*5, [9]*5)]) == dict(perm_p=1, superiority=0.5, min_wins=0, max_wins=0)


def test_decisions_keep_original_gates():
    row = dict(comparison="F1-colored", wins=14, median_ms=1, family="F1", holm_p=0.01, declared_p=0.005)
    assert m.decision(row, []) == "fail"
    assert m.decision({**row, "wins": 15}, []) == "pass"
    assert m.decision({**row, "wins": 15, "holm_p": 0.05}, []) == "fail"
    assert m.decision({**row, "wins": 15, "median_ms": 0}, []) == "fail"
    assert m.decision({"comparison": "single-standard"}, []) == "reported"
    # Pooling all successes is irrelevant for A2.
    assert m.decision({"comparison": "A2"}, [{"wins": 5, "median_ms": 7}]*2) == "fail"
    assert m.decision({"comparison": "A2"}, [{"wins": 4, "median_ms": 1}]*3) == "pass"


@pytest.mark.parametrize("change", [{"game_verify": "0"}, {"replay_ms": "19"}, {"base_ms": "20"},
                                     {"budget_ticks": "21"}, {"commit": "unknown"}])
def test_audit_validation(change):
    record = dict(base_ms="21", budget_ticks="20", final_ms="18", replay_ms="18", game_verify="1", commit="81522d3",
                  ticks="20", passes="4", finished="2", wall_s="4.55", score_calls="", fallback_calls="")
    assert m.audit_row(record, 21, 20, "fixture")["final_ms"] == 18
    with pytest.raises(ValueError, match="fixture"):
        m.audit_row({**record, **change}, 21, 20, "fixture")


def test_archived_coverage_and_mismatch_detection():
    rows = m.load_runs(ARCHIVE / "runs.csv")
    assert Counter(r["cohort"] for r in rows) == {"human": 20, "known": 120, "mechanism": 150, "repeat": 10}
    assert len(m.lap_index(rows)) == len({r["run"] for r in rows}) == 300
    assert sum(r["evidence"] == "manifest" for r in rows) == 15
    with pytest.raises(ValueError):
        m.lap_index(rows[1:])
    with pytest.raises(ValueError):
        m.lap_index(rows + [rows[0]])
    for change in (dict(position=3), dict(seed=1), dict(ticks=0), dict(verified_gain_ms=0), dict(budget_ticks=5)):
        with pytest.raises(ValueError):
            m.lap_index([{**rows[0], **change}, *rows[1:]])


def test_portable_reproduction(tmp_path):
    runs = ARCHIVE / "runs.csv"
    args = ["--runs", str(runs), "--out", str(tmp_path)]
    m.main(args)
    for name in ("runs", "comparisons", "tracks", "pairs", "repeats"):
        assert (tmp_path / f"{name}.csv").read_bytes() == (ARCHIVE / f"{name}.csv").read_bytes()
    (tmp_path / "pairs.csv").write_text("changed")
    with pytest.raises(ValueError, match="pairs.csv"):
        m.main([*args, "--check"])
    assert (tmp_path / "pairs.csv").read_text() == "changed"
