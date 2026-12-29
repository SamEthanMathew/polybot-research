"""Game-free tests for Direction A diagnostics and reduced evidence."""

import hashlib
from pathlib import Path

import numpy as np
import pytest

pd = pytest.importorskip("pandas")
pytest.importorskip("scipy")
pytest.importorskip("matplotlib")
from tools import acg_audit as audit  # noqa: E402
from tools import acg_passes as passes  # noqa: E402
from tools import acg_robustness as robust  # noqa: E402
from tools import acg_verify as verify  # noqa: E402


def test_same_row_cost_difference_and_miss_fallback():
    # At 10 ms we match a 19 ms row. The 1 m/s deficit costs 20 ms in both.
    row = dict(u=19, deficit=1, distance=.5, angle=4)
    r = dict(standard=row, single=dict(row), J=81, cost=111)
    robust.check_costs(r, t=10, base=100)
    with pytest.raises(ValueError, match="Single score"):
        robust.check_costs(dict(r, cost=110), 10, 100)
    with pytest.raises(ValueError, match="missed valid match"):
        robust.check_costs(dict(r, single=None, cost=182), 10, 100)
    miss = dict(standard=dict(row, distance=3), single=None, J=331, cost=432)
    robust.check_costs(miss, 10, 100)
    with pytest.raises(ValueError, match="matched gate"):
        robust.check_costs(dict(r, single=dict(row, angle=31)), 10, 100)


def test_start_restriction_keeps_distinct_cases_and_output_multiplicity():
    trial = dict(search="forward", profile="winter-3", lead_ms=3, base_ms=100, outputs=3, on_start=2,
                 one_update=1, same_row=True, matched=True, favourable=True, tracking_ms=101,
                 offset_ms=-4, finish_ms=None, best_grid_ms=98)
    other = dict(trial, lead_ms=4, on_start=0, one_update=0, finish_ms=99, best_grid_ms=99)
    rows = {r["sample"]: r for r in robust.match_counts(pd.DataFrame([trial, other])) if r["profile"] == "all"}
    assert rows["ahead"]["outputs"] == 6 and rows["ahead"]["distinct"] == 2
    assert rows["ahead"]["gains"] == 1 and rows["ahead"]["grid_gains"] == 2
    assert rows["ahead_on_start"]["outputs"] == 2 and rows["ahead_on_start"]["distinct"] == 1
    assert rows["ahead_one_update"]["outputs"] == 1 and rows["ahead_on_start"]["finishes"] == 0


def test_diagnostic_conditions_on_input_changes_and_excludes_flip_trials():
    settings = dict(gridMs=100, edits=64, windowMs=1000, checkpointSlackMs=2000, finishSlackMs=2000,
                    endMarginMs=50, modes=["open"])
    rows = [
        ["edit", "open", 1, 1, -1],
        ["edit", "open", 1, 1, 0],
        ["edit", "open", 1, 1, 21],
        ["edit", "open", 1, 0, None],
        *([["edit", "open", 0, 1, 0]] * 60),
        ["flip", "open", 1, 1, -2],
    ]
    record = dict(params=settings, seed=1, base_frames=1050, crossings=[730],
                  columns=["kind", "mode", "changed", "finished", "delta_ms"],
                  points=[dict(t=0, rows=rows)])
    result, = audit.extract_profile("fixture", "test", record)
    assert (result["changed"], result["finishes"], result["tied"], result["faster"], result["close"]) == (4, 3, 1, 1, 2)


def test_horizon_includes_equal_threshold_and_clips_last_window():
    t = np.arange(20)*100
    assert audit.horizon(t, np.zeros(20), 3000) is None
    s = np.zeros(20)
    s[-1] = 1
    assert audit.horizon(t, s, 3000) == 3000
    s[-1] = .19
    assert audit.horizon(t, s, 3000) == 1300


def test_placement_ties_empty_and_mass():
    times = np.arange(10)*100
    assert audit.auc_stats(times, np.zeros(10), [[], []], 2000) == (None, None, None)
    assert np.allclose(audit.auc_stats(times, np.zeros(10), [[100, 200], [999]], 2000), [.5]*3)
    observed = robust.exact_placement(times, 2000)
    # Independent direct enumeration over every length and start for this short lap.
    expected = np.zeros(len(times))
    for length in range(100, 1500):
        n = 2000-50-length
        assigned = np.clip(np.rint(np.arange(n)/100).astype(int), 0, len(times)-1)
        expected += np.bincount(assigned, minlength=len(times))/n/1400
    assert np.allclose(observed, expected)
    assert observed[-1] > observed[-2]  # starts beyond last point map to it


def test_outcomes_failures_and_discordance():
    rows = [dict(base=100, final=90, fixed=f, aligned=a)
            for f, a in [(None, 80), (95, 98), (88, None), (100, 101)]]
    out = audit.outcomes(rows)
    assert (out["both"], out["only_fixed"], out["only_aligned"], out["neither"]) == (1, 1, 1, 1)
    assert out["fixed_kept"] == out["aligned_kept"] == 1
    for key in ("fixed", "aligned"):
        assert sum(out[f"{key}_{k}"] for k in ("won", "tied", "lost", "miss")) == len(rows)


def test_bounded_offsets_deduplicate_by_strongest_gain():
    frame = pd.DataFrame([
        dict(key="a", id="one", search="forward", final=96, base=100, fixed=None,
             at=49, resume=50, lead=1, profile="winter-5"),
        dict(key="a", id="two", search="forward", final=90, base=100, fixed=None,
             at=49, resume=50, lead=1, profile="winter-5"),
        dict(key="b", id="three", search="forward", final=98, base=100, fixed=None,
             at=50, resume=50, lead=0, profile="winter-5"),
    ])
    report = dict(config={"radius": 1}, results=[
        dict(key="a", times=[93, None, 100]), dict(key="b", times=[None, None, None])])
    assert not robust.offset_rows(frame, report, 0).has_finish.any()
    summary = pd.DataFrame(robust.offset_summary(robust.offset_rows(frame, report, 1)))
    dense = summary.query("profile=='all' and sample=='all'").set_index("unit")
    assert tuple(dense.loc["output", ["n", "finish", "gain", "full"]]) == (3, 2, 2, 1)
    assert tuple(dense.loc["unique", ["n", "finish", "gain", "full"]]) == (2, 1, 1, 0)
    report["results"][0]["times"][1] = 90
    with pytest.raises(ValueError):
        robust.offset_rows(frame, report, 1)


def test_first_pass_checks_both_failure_and_verification():
    key = ("winter-5", 7, 0)
    common = dict(track=key[0], seed=key[1], worker=key[2], base_ms=123, ticks=200, cpu_us=1, wall_ms=1)
    a = dict(**common, scheme="single", finish_ms=120, verified=True, first_changed=1, n_changed=3)
    b = dict(**common, scheme="standard", finish_ms=None, verified=None, first_changed=None, n_changed=None)
    expected = {(*key, "single"): (123, 120), (*key, "standard"): (123, None)}
    passes.validate([a, b], expected, key)
    with pytest.raises(ValueError):
        passes.validate([{**a, "verified": False}, b], expected, key)
    with pytest.raises(ValueError):
        passes.validate([a, a], expected, key)
    with pytest.raises(ValueError):
        passes.validate([a, {**b, "finish_ms": 120}], expected, key)


def test_archived_diagnostics_and_early_streams():
    runs, events = verify.verify_reference()
    verify.verify_diagnostic(runs, events)
    verify.verify_interventions()
    verify.verify_first()
    verify.verify_secondary()
    earlier = passes.load_initial()
    assert len(passes.expected(earlier)) == 800
    all_scores = pd.read_csv(verify.BASE / "pairs.csv")
    blocks = robust.seed_blocks(all_scores)
    assert len(blocks) == 6 and blocks[1]["comparison"] == "F1-keymix"
    assert blocks[1]["seed_block_p"] == .0625


def test_interventions_match_plans_and_are_asset_free():
    for source in ["suffix", "suffix_unpruned"]:
        report = audit.read_json(audit.AUDIT / f"{source}.json")
        assert report["planHash"] == hashlib.sha256(audit.PLAN.read_bytes()).hexdigest()
        assert len(report["rows"]) == 612
        assert all(not set(row).intersection({"recording", "nickname", "controls", "keys"}) for row in report["rows"])
    assert audit.read_json(audit.AUDIT / "suffix_unpruned.json")["checkpointPruning"] is False


def test_complete_new_diagnostics_when_present(tmp_path: Path):
    if (audit.AUDIT / "first_replay.json").exists():
        passes.check_replay(passes.load_initial(), tmp_path)
        verify.verify_reconstruction()
    if (audit.AUDIT / "offsets.json").exists():
        robust.summary(tmp_path)
        verify.verify_offsets()
        summary = pd.read_csv(tmp_path / "offset_counts.csv")
        all_times = summary.query("profile=='all' and sample=='all' and radius_ms==200 and unit=='unique'")
        assert sum(all_times.attempts) == 173*401
