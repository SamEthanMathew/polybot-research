"""Regression tests for paired assignment and label weights. No simulator needed."""

from itertools import product

import numpy as np

from tools import acg_exchange as x


def test_count_and_direction_of_net_changes():
    a = [0, 1, 1, 1, 0]
    b = [0, 1, 0, 0, 1]
    assert x.paired_counts(a, b) == dict(
        n=5, both=1, first_only=2, second_only=1, neither=1, first=3, second=2, difference_pp=20
    )


def test_varying_cluster_sizes_are_not_equal_weights():
    rows = [dict(seed=0, worker=1, change=-1)] + [dict(seed=1, worker=2, change=1) for _ in range(3)]
    z = x.cluster_interval(rows, draws=500)
    assert z["observed"] == 50
    assert z["percentile_95"] == [-100.0, 100.0]
    assert z == x.cluster_interval(rows[::-1], draws=500)


def test_label_sample_repeats_whole_labels_not_observations():
    grouped = [[-1, -1, 0, 1], [2, 1], [-2, 0, 0, 1]]
    rows = [dict(seed=i, worker=0, change=v) for i, g in enumerate(grouped) for v in g]
    rng = np.random.default_rng(0)
    brute = []
    for _ in range(55):
        picks = rng.choice(len(grouped), size=len(grouped), replace=True)
        selected = [v for i in picks for v in grouped[i]]
        brute.append(100 * sum(selected) / len(selected))
    assert x.cluster_interval(rows, draws=55)["percentile_95"] == np.percentile(brute, [2.5, 97.5]).tolist()


def test_undefined_release_is_retained_and_distance_is_joined_by_donor():
    rows = []
    pair = "summer-5", 7, 0
    traces = {
        (*pair, donor): {h: dict(d=float(i * 10), angle=2) for h in (0, *x.DURATIONS)} for i, donor in enumerate(x.ARMS)
    }
    for receiver, (ms, mode) in product(x.ARMS, x.release.CELLS):
        donor = x.ARMS[1 - x.ARMS.index(receiver)] if mode == "exchange" else receiver
        expired = (receiver, ms, mode) == ("once", 8000, "exchange")
        failed = expired or (receiver, ms, mode) == ("standard", 3000, "own")
        rows.append(
            dict(
                track=pair[0],
                seed=pair[1],
                worker=pair[2],
                receiver=receiver,
                mode=mode,
                h=ms,
                b=1000,
                stream=111,
                control=False,
                base_ms=42000,
                ticks=87,
                release=None if expired else dict(distance=0),
                finish_ms=None if failed else 42001,
                terminal="deadline" if expired else "no_candidate" if failed else "finish",
                lock_sha256="same" if ms == 1000 else donor,
            )
        )
    table, flat = x.recovery_data(rows, traces)
    assert len(table) == 2 and len(flat) == 14
    assert all(r["changed_1"] == 0 and r["changed_3"] == r["changed_8"] == 1 for r in table)
    assert all(r["gain_ms"] == 0 for r in flat)
    (missing,) = [r for r in flat if not r["released"]]
    assert missing["donor_close"] is None and missing["donor_distance_m"] is None
    (first,) = [r for r in flat if r["seconds"] == 3 and r["assignment"] == "exchange" and r["receiver"] == "standard"]
    assert first["donor"] == "once" and first["donor_close"] == 0 and first["donor_distance_m"] == 10
    assert x.gap_summary(table)["change_pp"] == 100
    assert x.run_totals(flat)["by_deadline"] == 1 and x.run_totals(flat)["no_candidate"] == 1


def test_only_improvements_are_kept():
    gains = [x.s.gain(dict(base_ms=100, finish_ms=t)) for t in [104, None, 73, 100]]
    assert x.gain_stats(gains) == dict(improvements=1, sum_ms=27, mean_ms=6.75, median_ms=0)
    assert x.benefit([1, -1, 0, -8]) == dict(wins=1, ties=1, losses=2, mean_ms=-2, median_ms=-0.5, sum_ms=-8)


def test_archived_pairs_and_angles_are_jointly_filtered():
    pairs, arms = x.release.source()
    d = x.profiles(pairs, arms)
    assert len(pairs) == 122
    assert [sum(x.close(row[h]) for row in d.values()) for h in x.MOMENTS] == [244, 241, 216, 115, 26]
    assert x.close(dict(d=2, angle=30)) and not x.close(dict(d=0.1, angle=30.01))
    assert not x.close(dict(d=2.01, angle=0))


def test_late_denominators_exclude_unchanged_keys_and_keep_failures():
    from tools.acg_exchange_extensions import late_panel

    def sample(label, receiver, edit, finish):
        return dict(
            track="winter-5",
            seed=7,
            worker=label,
            receiver=receiver,
            changed=edit,
            own_ms=12200,
            cross_ms=finish,
            completed=int(finish is not None),
            left_ms=800,
            cross_gain_ms=(12300 - finish if finish else 0),
            same_checkpoint=1,
            close=1,
            own_gain_ms=100,
            first_change_ms=45 if edit else None,
            distance_m=0.125,
            heading_deg=0.25,
            speed_mps=0.5,
        )

    d = late_panel(
        [
            sample(0, "standard", 0, 12200),
            sample(0, "once", 1, None),
            sample(1, "standard", 1, 12000),
            sample(1, "once", 1, 12250),
            sample(2, "standard", 1, None),
            sample(2, "once", 1, None),
        ]
    )
    assert d["pair_counts"] == {0: 1, 1: 1, 2: 1}
    assert d["finishes"] == 3 and d["changed_finishes"] == 2
    assert d["changed_faster"] == 1 and d["changed_gains"] == 2
    assert d["changed"] == 5 and d["unchanged"] == 1
    assert d["near"] == d["same_checkpoint"] == 3
    assert d["by_receiver"]["standard"]["changed"] == 2


def test_editable_pool_distinguishes_segment_novelty_and_applied_novelty():
    from tools.acg_exchange_extensions import pool_audit

    def probe(i, new, mutated):
        return dict(
            a=i * 1000, seeded=True, changed=64, unique=50, novel=True, mutated=True, new_used=new, edited_used=mutated
        )

    r = pool_audit(dict(centres=[probe(0, True, True), probe(1, False, True), probe(2, True, False)]))
    assert r["novel_mutated"] == 3 and r["novel_applied"] == 2 and r["mutated_applied"] == 2
    assert r["novel_mutated_applied"] == 1 and r["first_change_ms"] == 0
    assert r["changed_slots"] == r["donor_slots"] == 192 and r["unique_in_pool"] == 150
    empty = pool_audit(dict(centres=[]))
    assert empty["first_change_ms"] is None and empty["decisions"] == 0


def test_runtime_verdicts_deduplicate_recordings_but_count_every_observation():
    from tools import acg_runtime_checks as z

    rows = [dict(id=f"tas/summer-4/1/{off}", group="tas", offset=off) for off in (-1, 0, 1)]
    for i, group in enumerate(["release", "editable", "late"]):
        rows.append(dict(id=str(i), track="summer-4", finish=13, digest=("a" if i < 2 else "b") * 64, group=group))
    results = {
        z.key(r): dict(id=z.key(r), encoding="1" * 64, accepted=r["id"] in ("1", "tas/summer-4/1/0")) for r in rows
    }
    summary = z.summarize(rows, results)
    assert summary["distinct"] == 2 and summary["checks"] == 5
    assert summary["observations"] == 3 and summary["accepted"] == 1
    assert summary["by_group"]["release"] == summary["by_group"]["editable"] == dict(n=1, accepted=1)
    assert summary["by_group"]["late"]["accepted"] == 0
    assert summary["original"][0] == dict(n=1, accepted=1)
    assert summary["original"][1] == summary["original"][-1] == dict(n=1, accepted=0)


def test_gjs_worker_harness_uses_the_requested_track_time_and_input(tmp_path):
    import json
    import shutil
    import subprocess

    import pytest

    from tools import acg_runtime_checks as z

    if not shutil.which("gjs") or subprocess.check_output(["gjs", "--version"], text=True).strip() != "gjs 1.80.2":
        pytest.skip("The optional GJS fixture requires the acquisition runtime")
    (tmp_path / "tracks").mkdir()
    (tmp_path / "init.json").write_text(json.dumps(dict(messageType=0, isRealtime=False)))
    (tmp_path / "tracks" / "summer-4.json").write_text(
        json.dumps(
            {"trackData": "a synthetic track", "mountainVertices": {"__f32": "AACAPw=="}, "mountainOffset": {"z": 12}}
        )
    )
    (tmp_path / "simulation_worker.bundle.js").write_text("""
    let ready = false;
    globalThis.onmessage = ({data: q}) => {
      if (q.messageType === 0) { ready = true; return; }
      const valid = ready && q.messageType === 1 && q.trackData === "a synthetic track"
        && q.mountainVertices[0] === 1 && q.mountainOffset.z === 12
        && atob(q.carRecording) === "ax" && q.targetFrames === 42;
      postMessage({carId: q.carId, result: valid});
    };
    """)
    requests = [dict(recording=k, target=n) for k, n in (("YXg", 42), ("YWE", 42), ("YXg", 43), ("YXg", 41))]
    assert z.call_worker(tmp_path, "summer-4", requests) == [True, False, False, False]


def test_immediate_and_delayed_use_identical_templates_and_distinct_base_conditions():
    from tools import acg_immediate_runs as zero

    pairs, arms = zero.release.source()
    immediate = zero.schedule(pairs, arms)
    after_three = zero.editable.schedule(pairs, arms)
    controls, ordinary = zero.release.schedule(pairs, arms)
    assert set(immediate).isdisjoint(controls)
    assert set(immediate).issubset(ordinary)
    assert set(after_three).issubset(ordinary)
    assert [k[:4] for k in immediate] == [k[:4] for k in after_three]
    assert all(k[-2:] == (0, "immediate") for k in immediate)
    assert all(k[-2:] == (3000, "exchange") for k in after_three)
    assert len(immediate) == 244


def test_an_equal_pool_requires_the_same_result_and_a_new_pool_still_needs_the_same_draws():
    import pytest

    from tools import acg_editable_runs as e

    row = dict(
        track="x",
        seed=1,
        worker=4,
        b=1000,
        receiver="once",
        h=0,
        mode="immediate",
        control=False,
        stream=10,
        base_ms=2000,
        prefix_sha256="a",
        lock_sha256="b",
        draws=3,
        prefix_ticks=1000,
        release=dict(lag=0),
        path=[dict(a=1000, draws=45, index=4)],
        finish_ms=1800,
    )
    donor = dict(row, centres=[dict(changed=0)], donor_sha256="other")
    assert e.compare(donor, row) == 1
    with pytest.raises(AssertionError):
        e.compare(dict(donor, finish_ms=1900), row)
    different = dict(donor, centres=[dict(changed=64)], finish_ms=1999)
    assert e.compare(different, row) == 0
    with pytest.raises(AssertionError):
        e.compare(dict(different, path=[dict(a=1000, draws=44, index=4)]), row)
    with pytest.raises(AssertionError):
        e.compare(dict(different, release=dict(lag=1)), row)


def test_desert_opening_example_and_all_late_results_are_counted_by_receiver():
    import csv

    from tools import acg_exchange_extensions as y

    pairs, _ = x.release.source()
    assert min(pairs) == ("desert-1", 7, 0)
    with (x.OUT / "late_cases.csv").open() as f:
        d = list(csv.DictReader(f))
    sample = {(r["stage"], r["receiver"]): r for r in d if (r["track"], int(r["seed"]), int(r["worker"])) == min(pairs)}
    assert len(sample) == 8
    for arm, time in zip(x.ARMS, [25161, 25216], strict=True):
        first = sample["opening", arm]
        assert (int(first["cut_ms"]), int(first["T"]) + 2000, int(first["own_ms"])) == (1000, 27139, time)
        assert int(first["first_change_ms"]) == 1444 and not first["cross_ms"]
        assert round(100 * float(first["distance_m"]), 2) == 1.08
        last = sample["last_1", arm]
        assert int(last["cut_ms"]) == 24139 and round(float(last["distance_m"]), 2) == 5.63
        assert last["cross_ms"] == ("26340" if arm == "once" else "")
    observed = x.s.read(x.OUT / "late_summary.json")["all"]
    for stage in y.STAGES:
        raw = [v for v in d if v["stage"] == stage]
        hit = [v for v in raw if v["cross_ms"]]
        totals = observed[stage]
        assert len(raw) == sum(int(v["changed"]) for v in raw) == 244
        assert len(hit) == totals["finishes"]
        assert sum(v["close"] == "1" for v in hit) == totals["near_finishes"]
        assert all(int(v["cross_ms"]) >= int(v["own_ms"]) for v in hit)
        assert sum(v["cross_ms"] == v["own_ms"] for v in hit) == totals["equal_time"]
        assert sum(int(v["cross_ms"]) < int(v["T"]) for v in hit) == totals["retained"]


def test_choice_controls_trace_gain_and_ties_to_all_splits():
    import csv

    with (x.OUT / "departure_cases.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len({(r["track"], r["seed"], r["worker"]) for r in rows}) == len(rows) == 200
    assert all(r["once_choice"] != r["forced_choice"] for r in rows)
    for r in rows:
        for arm in x.ALL_ARMS:
            gained = max(0, int(r["T"]) - int(r[arm + "_finish_ms"] or r["T"]))
            assert gained == int(r[arm + "_gain_ms"])
    d = [int(r["once_gain_ms"]) - int(r["forced_gain_ms"]) for r in rows]
    assert (sum(d), sum(v > 0 for v in d), d.count(0), sum(v < 0 for v in d)) == (23, 13, 176, 11)
