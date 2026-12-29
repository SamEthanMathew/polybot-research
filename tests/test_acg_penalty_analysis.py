"""Tests of the prospective study's reductions. Artificial inputs only."""

import importlib
import sys
from copy import deepcopy
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
try:
    study = importlib.import_module("acg_penalty_analysis")
    export = importlib.import_module("acg_penalty_export")
    transfer = importlib.import_module("acg_transfer_runs")
finally:
    sys.path.pop(0)


def dev_row(finish, ticks, changed):
    return dict(base_ms=120, finish_ms=finish, ticks=ticks, n_changed=changed, wall_ms=100, cpu_us=10000)


def test_attempts_keep_ties_failures_and_slower_finishes():
    rows = [dev_row(120, 120, 0), dev_row(None, 80, None), dev_row(160, 360, 1), dev_row(110, 440, 1)]
    report = study.dev_arm(rows)
    assert report["attempts"] == 4 and report["finishes"] == 3
    assert report["identical"] == report["tied"] == report["improved"] == 1
    assert report["saved_ms"] == 10
    assert report["ms_per_billion"] == 10_000_000


def test_split_subset_equal_track_weight():
    left, right = dev_row(110, 100, 40), dev_row(None, 150, None)
    sample = [dict(track="summer-5", a=left, b=right)] * 7 + [dict(track="winter-3", a=right, b=left)]
    results = study.contrast(sample, "a", "b")
    assert results["sum_ms"] == 60 and results["median_ms"] == 10
    assert results["equal_track_mean_ms"] == 0
    assert study.contrast([], "a", "b")["equal_track_mean_ms"] is None


def test_shadow_effective_disagreement_vs_raw_index():
    def decision(i, winners, choices):
        return dict(s=i * 1000, winners=winners, choices=choices, gated=5)

    paths = [
        [
            decision(0, [0, 1, 0, 0, 0], [0] * 5),
            decision(1, [1, 2, 2, 2, 1], [1, 2, 2, 2, 1]),
            decision(2, [7, 9, 7, 9, 9], [7, 9, 7, 9, 9]),
        ],
        [decision(0, [-1] * 5, [-1] * 5)],
    ]
    s = study.shadow(paths)
    assert s["no_valid"] == s["single_same_passes"] == 1
    assert s["pools"] == 4 and s["disagreements"]["n"] == 2 and s["first"]["n"] == 1
    assert s["first_relaxed_choice_reproduced_by"]["distance_only"] == 1
    assert s["first"]["single"]["relaxed"] == 1 and s["median_first_ms"] == 1000


def completed_job(arm="relaxed", improved=True):
    base = 49815
    digest = "a" * 64
    tick = 0
    # Full-cost synthetic passes give a ledger ending less than one segment from the cap.
    passes = []
    best, trace = base, base
    cap = 600_000_000
    while tick + trace + 517000 <= cap:
        start = tick
        tick += trace
        limit = best + 300
        n = 0
        while n * 1000 < limit:
            cost = study.confirm_charge(limit - n * 1000)
            if tick + cost > cap:
                break
            tick += cost
            n += 1
        interrupted = n * 1000 < limit
        finish = best - 1 if improved and not passes else None
        if finish is not None:
            # The synthetic finish commits in the 50th segment, not the 51st.
            tick -= study.confirm_charge(limit - 50000) + 50000 - finish
            n -= 1
        retained = finish or best
        passes.append(
            dict(
                stream=1_000_000 + len(passes),
                ref_ms=best,
                trace=trace,
                steps=tick - start - trace,
                spent=tick,
                segments=n,
                interrupted=interrupted,
                finish_ms=finish,
                verified=True if finish else None,
                input_sha256=digest if finish else None,
                retained_ms=retained,
                elapsed_ms=10 * len(passes),
            )
        )
        trace = retained if retained < best else 0
        best = retained
    return dict(
        track="desert-2",
        rep=0,
        scheme=arm,
        base_ms=base,
        finish_ms=best,
        input_sha256=digest,
        verified=True,
        budget=cap,
        ticks=tick,
        unused=cap - tick,
        wall_ms=1000,
        verification_ms=10,
        cpu_us=5000,
        passes=passes,
    )


def test_charges_censoring_and_completed_denominator():
    a, b = completed_job(), completed_job("standard", False)
    for r in [a, b]:
        study.verify_job(r, 49815)
        assert r["passes"][-1]["interrupted"]
    s = study.transfer_arm([a, b])
    assert s["completed"] == len(a["passes"]) + len(b["passes"]) - 2
    assert s["finish_rate"] == 1 / s["completed"] and s["interrupted"] == 2
    assert s["censored"] == s["improved"] == 1 and s["any_improvement"] == 0.5
    assert study.first_event(b)["first_ticks"] == b["budget"]
    assert study.first_event(a)["first_ticks"] == a["passes"][0]["spent"]
    assert s["restricted_mean_fraction"] == (study.first_event(a)["fraction"] + 1) / 2
    assert study.transfer_arm([b])["median_fraction_to_gain"] is None


@pytest.mark.parametrize(
    ("j", "field", "value"),
    [
        (1, "trace", 0),
        (0, "steps", 1),
        (1, "stream", 1000000),
        (0, "verified", None),
        (0, "retained_ms", 49815),
        (0, "interrupted", True),
    ],
)
def test_broken_pass_ledgers_fail(j, field, value):
    r = completed_job()
    r["passes"][j][field] = value
    with pytest.raises(AssertionError):
        study.verify_job(r, 49815)


def test_equal_cutoff_includes_exact_completion():
    row = dict(base_ms=10, budget=100, passes=[dict(retained_ms=8, spent=25), dict(retained_ms=6, spent=51)])
    assert [study.at_quarter(row, q) for q in range(1, 5)] == [8, 8, 6, 6]


def test_only_allowlisted_export_fields():
    row = completed_job()
    private = deepcopy(row)
    private["recording"] = "private replay"
    private["passes"][0]["playerId"] = 100
    assert export.reduced_run(private) == row


def test_schedule_and_sources_match_protocol():
    jobs = transfer.jobs()
    assert len(set(jobs)) == len(jobs) == 110
    for (a, i, x), (b, j, y) in zip(jobs[::2], jobs[1::2], strict=True):
        assert a == b and i == j and x != y
        assert (x == "relaxed") == bool((study.stats.TRACKS.index(a) + i) % 2)
    assert sum(transfer.budget(t) for t, _, _ in jobs) == 30880000000
    assert study.sha(study.PAPER / "protocol.md") == study.PLAN
    assert study.sha(study.AUDIT / "first_replay.json") == study.ARCHIVE


def test_full_no_split_development_fixture():
    # Synthetic no-finish fixture for coverage, row indexing, archived matches and gates.
    metadata = {t: {"tas": [{"frames": 100}]} for t in study.DEV}
    campaigns, old = [], []
    decision = dict(s=0, draws=1000, gated=0, winners=[-1] * 5, choices=[-1] * 5)
    for t in study.DEV:
        for seed in study.SEEDS:
            for worker in range(16):
                common = dict(
                    track=t,
                    seed=seed,
                    worker=worker,
                    stream=1000 * seed + worker,
                    base_ms=100,
                    finish_ms=None,
                    n_changed=None,
                    first_changed=None,
                    verified=None,
                    ticks=1200,
                    wall_ms=1,
                    cpu_us=1000,
                )
                old.extend([dict(common, scheme=arm) for arm in ["standard", "single"]])
                for arm in ["standard", "once", "relaxed"] if worker < 8 else ["relaxed"]:
                    campaigns.append(
                        dict(
                            common,
                            scheme=arm,
                            decisions=[decision],
                            first_split=None,
                            prefix_sha256="1" * 64,
                            path_sha256="1" * 64,
                            input_sha256=None,
                        )
                    )
    gate = dict(
        relaxed_passes=400,
        controlled_pairs=200,
        verified_finishes=0,
        strict_wins=0,
        winning_tracks=[],
        split_streams=0,
        worker_steps=960000,
        proceed=False,
    )
    streams = study.reconstruct(campaigns, old, gate, metadata)
    summary = study.dev_summary(streams)
    assert summary["continuous"]["all"]["ties"] == 400
    assert summary["isolated"]["all"]["ties"] == 200
    assert summary["comparison_to_single"]["all"]["blocks"]["ci95_ms"] == [0, 0]
    assert summary["repeated_vs_once"]["split"]["tracks"] == 0
    assert summary["shadow"]["all"]["single_same_passes"] == 400
    assert len(list(study.dev_pairs(streams))) == 400
    damaged = deepcopy(campaigns)
    damaged[0]["path_sha256"] = "2" * 64
    with pytest.raises(AssertionError):
        study.reconstruct(damaged, old, gate, metadata)


def test_complete_synthetic_transfer_excludes_duplicate():
    meta = {t: {"tas": [{"frames": 49700}, {"frames": 49815}]} for t in [*study.DEV, "summer-4", *study.stats.TRACKS]}
    rows = []
    for i, t in enumerate(study.stats.TRACKS):
        for rep in range(5):
            for arm in study.ARMS:
                r = completed_job(arm, arm == "relaxed")
                r.update(track=t, rep=rep)
                for p in r["passes"]:
                    p["stream"] += 1000000 * (10 * i + rep)
                rows.append(r)
    frozen = dict(verified_retained=110, nominal=30880000000, steps=sum(r["ticks"] for r in rows))
    # The synthetic race durations differ from the transfer panel's actual caps,
    # so the fixed-sum integrity check must reject the attempted replacement.
    with pytest.raises(AssertionError):
        study.verify_transfer(rows, frozen, meta)
    idx = {(r["track"], r["rep"], r["scheme"]): r for r in rows}
    overall, pairs, timing = study.transfer_summary(idx, meta)
    assert len(pairs) == 55 and len(timing) == 110 and overall["wins"] == 55
    assert overall["mean_ms"] == 1 and overall["percent_of_cap"]["25"]["wins"] == 55
    assert overall["arms"]["standard"]["censored"] == 55
    checks = [deepcopy(idx["summer-2", 0, arm]) for arm in study.ARMS]
    original = {"manifest_sha256": "2" * 64}
    report = dict(
        rep=0,
        track="summer-2",
        matched=True,
        checks=checks,
        transfer_manifest_sha256="2" * 64,
        manifest_sha256="3" * 64,
    )
    checks[0]["wall_ms"] += 1
    study.confirm_repeat(report, original, idx)
    checks[0]["passes"][3]["segments"] -= 1
    with pytest.raises(AssertionError):
        study.confirm_repeat(report, original, idx)


def test_following_reference_does_not_imply_identical_outcome():
    unchanged = dev_row(120, 100, 0)
    tie = dev_row(120, 100, 2)
    gain = dev_row(119, 100, 1)
    lost = dev_row(122, 100, 1)
    fail = dev_row(None, 100, None)
    data = [dict(a=unchanged, b=tie), dict(a=tie, b=lost), dict(a=gain, b=fail)]
    table = study.transitions(data, "a", "b")
    assert table["tied"]["copied"] == 1 and table["slower"]["tied"] == 1 and table["failed"]["improved"] == 1


def test_audited_split_decomposition_and_bad_metadata():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    try:
        check = importlib.import_module("acg_split_analysis")
    finally:
        sys.path.pop(0)
    a = dict(elapsed_ms=4000, matched_ms=4000, distance_m=0, heading_deg=0, speed_deficit_mps=0, index=0)
    b = dict(elapsed_ms=4000, matched_ms=4010, distance_m=1, heading_deg=1, speed_deficit_mps=0.25, index=1)
    assert check.reprice(b) == [100, -5]
    missed = dict(b, heading_deg=31)
    assert check.reprice(missed) == [250, 250]
    pool = [[0, 0], [100, -5]] + [[None, None] for _ in range(127)]
    assert check.first_winner(pool, 0) == 0 and check.first_winner(pool, 1) == 1
    event = dict(
        first_split=0,
        prefix_sha256="a" * 64,
        base_ms=15000,
        decisions=[dict(winners=[0, 1, 1, 1, 0], choices=[0, 1, 1, 1, 0])],
    )
    r = dict(
        first_ms=0,
        track="test",
        worker=0,
        seed=7,
        scores=pool,
        prefix_sha256="a" * 64,
        endpoints=[a, a, b],
        commit=dict(position_gap_m=0, speed_gap_mps=0, heading_gap_deg=1, changed_ticks=2),
        ticks=300000,
    )
    line = check.audit_row(r, event)
    assert line["extra_waiver_ms"] == 105 and line["relaxed_advantage_of_b_ms"] == 5
    report = check.descriptive([line])
    assert report["distinct_pose_or_speed"] == 1 and report["distinct_position"] == 0
    assert report["min_q1_median_q3_max"]["projection_ms"] == [5] * 5
    for bad in [
        dict(r, prefix_sha256="b" * 64),
        dict(r, endpoints=[a, a, missed]),
        dict(r, ticks=599999),
        dict(r, scores=[[0, 0], [100, -5], [-1, -1]] + pool[3:]),
    ]:
        with pytest.raises(AssertionError):
            check.audit_row(bad, event)


def test_time_sensitivity_keeps_ties_and_duplicate_actions():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    try:
        timing = importlib.import_module("acg_time_analysis")
    finally:
        sys.path.pop(0)
    measured = dict(
        first_ms=0,
        prefix_sha256="a" * 64,
        ticks=22000,
        scores=[[0, 0], [3, -0.2], [1, -0.1]] + [[None, None]] * 126,
        endpoints=[{}, {}, dict(matched_ms=4001, elapsed_ms=4000)],
    )
    source = dict(first_split=0, prefix_sha256="a" * 64, decisions=[dict(winners=[0, 1], choices=[0, 1])])
    row = dict(
        prefix_sha256="a" * 64,
        track="test",
        seed=7,
        worker=0,
        classes=[0, 1, 1] + [0] * 126,
        ticks=20000,
        refined_winners=[0, 2],
        shifts=[0, -0.2, 0.1] + [None] * 126,
    )
    a = timing.verify(row, measured, source)
    assert a["relaxed_gap_after"] == 0 and a["relaxed_unchanged"] and a["still_different"]
    b = timing.verify(dict(row, shifts=[0, -0.3, -0.2] + [None] * 126, refined_winners=[0, 0]), measured, source)
    assert not b["still_different"]
    table = timing.summary([a, b])
    assert table["relaxed"]["pairwise"] == {"strict": 0, "tie": 1, "reversed": 1}
    assert table["standard"]["pairwise"]["strict"] == 2 and table["still_different"] == 1
    with pytest.raises(AssertionError):
        timing.verify(dict(row, shifts=[0, -0.5, 0.55] + [None] * 126), measured, source)
