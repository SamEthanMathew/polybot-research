"""Post-review design and reduction checks using no game or private files."""

import csv
from collections import Counter
from itertools import product

import pytest

from tools import acg_exchange_review as review
from tools import acg_exchange_validation as valid
from tools import acg_first_empty as stops

x, s = review.x, review.s


def load(stem):
    return s.read(x.OUT / (stem + ".json"))


def ledger(name):
    with (x.OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def test_schedules_match_original_observations_and_driver_patches():
    pairs, arms = x.release.source()
    _, old = x.release.schedule(pairs, arms)
    clock = review.clock.schedule(pairs, arms)
    ablation = review.deadline.schedule(pairs, arms)
    assert set(clock) == {k for k in old if k[4:] in [(0, "immediate"), (3000, "exchange")]}
    assert set(ablation) == {k for k in old if k[4] in [3000, 8000]}
    assert len(set(clock) & set(ablation)) == 244
    assert len({k[:4] for k in clock + ablation}) == 244
    assert review.deadline.JS.read_text() == review.deadline.template()
    assert review.clock.JS.read_text() == review.clock.template()
    assert Counter(k[4:] for k in ablation) == {k: 244 for k in product([3000, 8000], ["own", "exchange"])}
    old, no_action = stops.schedule()
    assert len(no_action) == 146
    assert set(no_action) < set(ablation)
    assert Counter(old[k]["terminal"] for k in no_action) == {"deadline": 6, "no_candidate": 140}


def test_classification_of_first_and_later_unavailable_actions():
    first = dict(terminal="no_candidate", path=[dict(index=-1)])
    later = dict(first, path=[dict(index=0), dict(index=9), dict(index=-1)])
    assert review.stop(first) == "first_empty" and review.stop(later) == "later_empty"
    assert review.stop(dict(terminal="deadline", path=[])) == "deadline"
    with pytest.raises(AssertionError):
        review.stop(dict(first, path=[dict(index=0)]))


def test_proximity_selection_preserves_all_pre_release_terminations_and_directions():
    data = ledger("handoffs")
    assert len(data) == 244 * 3
    assert len({tuple(r[k] for k in ("track", "seed", "worker", "receiver", "seconds")) for r in data}) == len(data)
    three = [r for r in data if r["seconds"] == "3" and r["proximity"] == "near"]
    assert Counter(r["own"] + r["exchange"] for r in three) == {"11": 123, "10": 63, "01": 14, "00": 16}
    eight = [r for r in data if r["seconds"] == "8"]
    assert Counter(r["exchange_category"] for r in eight) == dict(
        deadline=6, first_empty=140, later_empty=49, limit=26, finish=23
    )
    assert all((r["proximity"] == "expired") == (r["exchange_category"] == "deadline") for r in eight)
    assert sum(r["committed"] == "1" for r in eight) == 98
    assert all(r["proximity"] == "outside" for r in eight if r["exchange_category"] == "first_empty")
    for h in ["1", "3", "8"]:
        rows = [r for r in data if r["seconds"] == h]
        assert sum(int(r["immediate"]) for r in rows) == 212
        assert Counter(r["receiver"] for r in rows) == {"standard": 122, "once": 122}


def test_draw_consistency_detects_divergent_shared_streams():
    base = dict(track="test", seed=1, worker=2, b=1000, h=3000, draws=40,
                path=[dict(a=4000, draws=50), dict(a=5000, draws=60)])
    matching = dict(base, path=[dict(a=4000, draws=50)])
    review.check_draw_consistency([base, matching])
    diverging = dict(base, path=[dict(a=4000, draws=51)])
    with pytest.raises(AssertionError):
        review.check_draw_consistency([base, diverging])


def test_stop_trace_requires_exact_accounting_and_the_correct_deadline():
    k = ("track", 1, 2, "once", 8000, "exchange")
    prev = dict(ticks=40000, b=1000, prefix_ticks=9000, terminal="no_candidate", path=[dict(draws=123, steps=129 * 21)])
    first = dict(at=9000, cp=0, cutoff=9020, late=False)
    end = dict(first, at=9021, late=True, n=129)
    row = dict(
        track=k[0],
        seed=k[1],
        worker=k[2],
        receiver=k[3],
        h=k[4],
        mode=k[5],
        ticks=40000,
        b=1000,
        terminal="no_candidate",
        draws=123,
        initial=first,
        stops=[end],
    )
    stops.verify(row, k, prev, [7020])
    for changed in (dict(n=128), dict(at=9020), dict(cutoff=9019), dict(late=False)):
        with pytest.raises(AssertionError):
            stops.verify(dict(row, stops=[dict(end, **changed)]), k, prev, [7020])


def test_recomputed_gap_pairs_by_label_and_receiver_even_if_rows_are_shuffled():
    records = []
    for h, mode in product([3, 8], ["own", "exchange"]):
        before = [1, 0] if mode == "own" else [0, int(h == 3)]
        after = [1, 1] if mode == "own" else [1, int(h == 8)]
        for j in [0, 1] if mode == "own" else [1, 0]:
            records.append(
                dict(
                    track="X",
                    seed=1,
                    worker=3,
                    receiver=x.ARMS[j],
                    seconds=h,
                    mode=mode,
                    committed=1,
                    category="finish" if after[j] else "limit",
                    same_path=0,
                    original=before[j],
                    original_gain_ms=before[j],
                    original_steps=10,
                    new=after[j],
                    new_gain_ms=after[j],
                    new_steps=12,
                )
            )
    effects = review.gap(records)
    assert effects["original_change_pp"] == 50 and effects["new_change_pp"] == -50
    assert effects["original_3"]["second_only"] == effects["original_3"]["first_only"] == 1
    assert effects["exchange_3"]["changed"]["gain"]["sum_ms"] == 0
    assert effects["exchange_3"]["changed"]["gain"]["wins"] == 1
    with pytest.raises(AssertionError):
        review.gap(records[:-1] + [dict(records[-1], receiver="unmatched")])


def test_runtime_union_counts_an_input_once_and_fails_closed_on_disagreement():
    a = dict(group="clock", track="X", digest="a" * 64, finish=880)
    b = dict(a, group="deadline")
    c = dict(b, finish=881)
    rows = [dict(id=valid.rt.key(r), accepted=True, encoding="d" * 64) for r in [a, c]]
    book = {}
    assert valid.add(book, [a], dict(results=rows[:1])) == dict(checked=1, additional=1, accepted=1, observations=1)
    assert valid.add(book, [a, b, c], dict(results=rows)) == dict(checked=2, additional=1, accepted=2, observations=3)
    for alt in [[], [rows[0], rows[0]], [dict(rows[0], accepted=False)], [dict(rows[0], accepted=1)]]:
        with pytest.raises(AssertionError):
            valid.add(book, [a], dict(results=alt))


def test_final_series_clock_reconstructions_match_all_decisions_and_source_controls():
    data = ledger("pool_choices")
    records = ledger("timing_control")
    assert len(data) == len(records) == 488
    assert sum(int(r["decisions"]) for r in data) == 14651
    keys = ("track", "seed", "worker", "seconds", "receiver")
    for u, v in zip(data, records, strict=True):
        assert tuple(u[k] for k in keys) == tuple(v[k] for k in keys)
        assert u["outside_both"] == v["outside_both"]
        assert u["first_changed_pool"] == v["first_changed_pool"]
        if u["same_suffix"] == "1":
            assert int(u["outside_base"]) > 0 and int(u["outside_both"]) == 0
            assert not u["first_changed_pool"] and v["partner_ms"] == v["clock_ms"]
    for h, n in [("0", 10), ("3", 108)]:
        subset = [r for r in data if r["seconds"] == h]
        assert sum(r["same_suffix"] == "1" for r in subset) == 19
        assert sum(r["first_base"] == "0" for r in subset) == n
        assert sum(bool(r["first_base"]) for r in subset) == 229
        for field in ("base", "clock", "both", "mutated"):
            for r in subset:
                assert bool(r["first_" + field]) == (int(r["outside_" + field]) > 0)


def test_final_series_removed_cutoffs_keep_finish_bound_and_the_same_976_cells():
    d = load("deadline")["rows"]
    out = load("deadline_summary")
    assert len(d) == len(ledger("deadline_cases")) == 976
    for r in d:
        assert r["release"] is not None and r["prefix_ticks"] == r["b"] + r["h"]
        assert r["end_frame"] <= r["base_ms"] + 300
    blocks = out["by_previous"]
    assert sum(v["n"] for v in blocks.values()) == 244
    assert sum(v["unpruned"]["finished"] for v in blocks.values()) == out["all"]["new_8"]["second"]
    assert sum(v["pruned"]["finished"] for v in blocks.values()) == 23
    assert out["total_steps"] == sum(r["ticks"] for r in d)
    for h in [3, 8]:
        row = out["all"][f"new_{h}"]
        for n, field in [("own", "first"), ("exchange", "second")]:
            assert row[field] == sum(r["finish_ms"] is not None for r in d if r["h"] == 1000 * h and r["mode"] == n)


def test_final_series_simple_actions_and_robot_ledger_preserve_repeated_outputs():
    data = ledger("cut_controls")
    summary = load("cut_summary")
    assert len(data) == 976 and len(ledger("opening_measures")) == 122
    for stage, group in summary["controls"].items():
        rows = [r for r in data if r["stage"] == stage]
        assert len(rows) == 244
        for policy in ("hold", "throttle", "exchange"):
            hit = [r for r in rows if r[policy + "_ms"]]
            assert len(hit) == group[policy]["finished"]
            assert sum(int(r[policy + "_ms"]) <= int(r["T"]) + 300 for r in hit) == group[policy]["tighter"]
            assert sum(int(r[policy + "_ms"]) < int(r["own_ms"]) for r in hit) == group[policy]["faster"]
    entries = ledger("runtime_cases") + ledger("runtime_additions")
    totals = load("runtime_combined")["combined"]
    successful = [r for r in entries if r["group"] != "tas"]
    assert len(successful) == totals["observations"]
    assert len({r["check"] for r in successful}) == totals["distinct"]
    assert len({r["check"] for r in successful if int(r["accepted"])}) == totals["accepted"]
    assert sum(r["group"] == "tas" for r in entries) == 111


def test_small_opening_and_simple_controls_agree_with_the_worked_example():
    import statistics

    mask = ledger("opening_measures")
    assert len(mask) == 122
    assert all((r["wheels_a"], r["wheels_b"], r["same_contacts"]) == ("4", "4", "1") for r in mask)
    totals = []
    for h in ("1", "3", "8"):
        counts = [int(r["changed_" + h]) for r in mask]
        totals.append(statistics.median(counts))
        assert counts.count(0) == (16 if h == "1" else 0)
    assert totals == [21, 65, 436.5]
    high = {(r["track"], r["seed"], r["worker"]) for r in mask if int(r["changed_1"]) > 21}
    assert len(high) == 59
    discord = [r for r in ledger("release_pairs") if r["own_1"] != r["exchange_1"]]
    assert len(discord) == 43
    assert sum((r["track"], r["seed"], r["worker"]) in high for r in discord) == 39

    def ex(v):
        return v["track"] == "desert-1" and v["seed"] == "7" and v["worker"] == "0"

    (first,) = [r for r in mask if ex(r)]
    assert [int(first["changed_" + h]) for h in ("1", "3", "8")] == [0, 27, 727]
    cells = {(r["seconds"], r["assignment"]): r for r in ledger("release_runs") if ex(r) and r["receiver"] == "once"}
    assert cells["3", "own"]["finish_ms"] == "25229"
    assert cells["3", "exchange"]["terminal"] == "limit"
    assert round(float(cells["3", "exchange"]["donor_distance_m"]) * 100, 1) == 12.1
    (last,) = [r for r in ledger("cut_controls") if ex(r) and r["stage"] == "last_1" and r["receiver"] == "once"]
    assert last["exchange_ms"] == "26340" and not last["hold_ms"] and not last["throttle_ms"]


def test_all_empty_first_pools_lose_every_candidate_at_one_common_checkpoint_time():
    data = load("stops")["rows"]
    assert len(data) == 146
    pools = [r for r in data if r["stops"]]
    assert len(pools) == 140
    for row in pools:
        start = row["initial"]["at"]
        assert start == row["b"] + 8000
        assert len({v["at"] for v in row["stops"]}) == 1
        assert sum(v["n"] for v in row["stops"]) == 129
        assert all(v["late"] and v["at"] == v["cutoff"] + 1 for v in row["stops"])
    offsets = [r["stops"][0]["at"] - r["initial"]["at"] for r in pools]
    assert min(offsets) == 624 and max(offsets) == 3729
    assert sum(v > 1000 for v in offsets) == 100


def test_prefix_exclusions_match_removing_whole_groups_of_both_assignments():
    import statistics

    values = ledger("standard_prefixes")
    assert len(values) == 7 and sum(int(v["pairs"]) for v in values) == 122
    for v in values:
        # In this panel there is one distinct Standard prefix for each track and cut time.
        excluded = [r for r in ledger("release_pairs") if (r["track"], r["b"]) != (v["track"], v["b"])]
        assert len(excluded) == 244 - 2 * int(v["pairs"])
        pooled = 100 * statistics.mean(int(r["change"]) for r in excluded)
        assert float(v["without_pp"]) == pytest.approx(pooled)
    assert round(statistics.mean(float(v["change_pp"]) for v in values), 1) == 41.9


def test_final_series_offers_match_selection_at_each_visited_first_decision():
    choices = ledger("pool_choices")
    offers = ledger("first_opportunities")
    assert len(choices) == len(offers) == 488
    counts = load("offer_summary")
    for r, v in zip(choices, offers, strict=True):
        assert v["track"] == r["track"] and v["receiver"] == r["receiver"]
        assert v["seed"] == r["seed"] and v["worker"] == r["worker"]
        assert int(v["h"]) == 1000 * int(r["seconds"])
        assert (r["first_both"] == "0") == (v["chosenExclusive"] == "True")
        assert int(v["finite"]) <= int(v["distinct"]) <= int(v["slots"]) <= 64
        if r["same_suffix"] == "1":
            assert int(v["distinct"]) == 0
    for h, chosen in [("0", 1), ("3", 74)]:
        total = counts[h]["all"]
        assert total["chosen"] == chosen
        assert total["offered"] >= total["viable"] >= total["preferred_to_aligned"] >= chosen
        assert total["exclusive_minimum"] <= chosen <= total["exclusive_minimum"] + total["shared_minimum"]


def test_same_donor_comparison_uses_each_existing_recovery_twice():
    pairs = ledger("donor_pairs")
    handoffs = ledger("handoffs")
    assert len(pairs) == len(handoffs) == 732
    key_fields = ("track", "seed", "worker", "seconds", "receiver")

    def key(row):
        return tuple(row[k] for k in key_fields)

    index = {key(row): row for row in handoffs}
    assert len(index) == len({key(row) for row in pairs}) == 732
    for a, b in zip(pairs, handoffs, strict=True):
        assert all(a[k] == b[k] for k in ("track", "seed", "worker", "receiver", "seconds", "proximity"))
        assert a["other_finish"] == b["exchange"]
        assert {a["receiver"], a["donor"]} == {"standard", "once"}
        donor_key = (*key(a)[:-1], a["donor"])
        assert a["donor_finish"] == index[donor_key]["own"]
    selected = [r for r in pairs if r["seconds"] == "3" and r["proximity"] == "near"]
    assert Counter((r["donor_finish"], r["other_finish"]) for r in selected) == {
        ("1", "1"): 126,
        ("1", "0"): 64,
        ("0", "1"): 11,
        ("0", "0"): 15,
    }
    result = load("donor_summary")["3"]["near"]
    assert result["n"] == 216 and result["first"] == 190 and result["second"] == 137
    locks = {(r["track"], r["seed"], r["worker"], r["seconds"]): r for r in ledger("reference_locks")}
    for flag, label, expected in (("1", "near_reference", (107, 31, 4)), ("0", "near_changed", (109, 33, 7))):
        group = [r for r in selected if locks[r["track"], r["seed"], r["worker"], "3"][r["donor"] + "_matches"] == flag]
        cells = Counter((r["donor_finish"], r["other_finish"]) for r in group)
        assert (len(group), cells["1", "0"], cells["0", "1"]) == expected
        assert tuple(load("donor_summary")["3"][label][k] for k in ("n", "first_only", "second_only")) == expected


def test_final_decision_must_reach_the_recorded_finish():
    case = dict(
        terminal="finish",
        prefix_ticks=1000,
        base_ms=5000,
        end_frame=2350,
        finish_ms=2350,
        path=[dict(a=1000, index=1), dict(a=2000, index=0)],
    )
    review.check_final_decision(case)
    with pytest.raises(AssertionError):
        review.check_final_decision(dict(case, path=case["path"][:-1]))
    with pytest.raises(AssertionError):
        review.check_final_decision(dict(case, end_frame=2450))
    empty = dict(
        terminal="no_candidate",
        prefix_ticks=1000,
        base_ms=5000,
        end_frame=1000,
        finish_ms=None,
        path=[dict(a=1000, index=-1)],
    )
    review.check_final_decision(empty)
    with pytest.raises(AssertionError):
        review.check_final_decision(dict(empty, end_frame=1001))


def test_changed_reference_sensitivity_keeps_both_receivers_in_each_pair():
    p, _ = x.release.source()
    selected = {k for k, pair in p.items() if pair["standard"]["changed"] and pair["once"]["changed"]}
    assert len(selected) == 103
    rows = ledger("handoffs")
    output = load("changed_reference_summary")
    for h, counts in (("3", (186, 121)), ("8", (193, 16))):
        block = [r for r in rows if r["seconds"] == h and (r["track"], int(r["seed"]), int(r["worker"])) in selected]
        assert len(block) == 206
        assert (sum(int(r["own"]) for r in block), sum(int(r["exchange"]) for r in block)) == counts
        assert (output[h]["first"], output[h]["second"]) == counts
    assert round(output["change_pp"], 1) == 54.4


def test_planned_playback_reference_matches_are_anchored_by_unchanged_prefixes():
    pairs, arms = x.release.source()
    raw = {
        (r["track"], r["seed"], r["worker"], r["receiver"], r["h"], r["mode"]): r
        for r in load("release")["rows"]
        if not r["control"]
    }
    locks = ledger("reference_locks")
    assert len(locks) == 3 * len(pairs)
    assert {(r["track"], int(r["seed"]), int(r["worker"]), int(r["seconds"])) for r in locks} == {
        (*k, h) for k in pairs for h in (1, 3, 8)
    }
    observed = {}
    for r in locks:
        key = (r["track"], int(r["seed"]), int(r["worker"]))
        h = int(r["seconds"])
        assert key in pairs and int(r["b"]) == pairs[key]["b"]
        anchor = next(
            k
            for k in pairs
            if k[0] == key[0]
            and pairs[k]["b"] == int(r["b"])
            and (
                arms[*k, "standard"]["first_changed"] < 0
                or arms[*k, "standard"]["first_changed"] >= int(r["b"]) + 1000 * h
            )
        )
        base = raw[*anchor, "standard", 1000 * h, "own"]["lock_sha256"]
        for label in ("standard", "once"):
            actual = int(raw[*key, label, 1000 * h, "own"]["lock_sha256"] == base)
            assert int(r[label + "_matches"]) == actual
        observed.setdefault(h, []).append(r)
    for h, counts in ((1, (121, 17)), (3, (121, 0)), (8, (74, 0))):
        assert len(observed[h]) == 122
        assert tuple(sum(int(r[a + "_matches"]) for r in observed[h]) for a in ("standard", "once")) == counts
        assert tuple(load("reference_lock_summary")[str(h)]["all"][a] for a in ("standard", "once")) == counts
    selected = {
        (r["track"], int(r["seed"]), int(r["worker"]))
        for r in observed[8]
        if r["standard_matches"] == r["once_matches"] == "0"
    }
    outcomes = [
        r
        for r in ledger("handoffs")
        if r["seconds"] == "8" and (r["track"], int(r["seed"]), int(r["worker"])) in selected
    ]
    assert len(selected) == 48 and len(outcomes) == 96
    assert tuple(sum(int(r[name]) for r in outcomes) for name in ("own", "exchange")) == (85, 11)
    three = [
        r
        for r in ledger("handoffs")
        if r["seconds"] == "3" and (r["track"], int(r["seed"]), int(r["worker"])) in selected
    ]
    assert len(three) == 96
    assert tuple(sum(int(r[name]) for r in three) for name in ("own", "exchange")) == (85, 47)
    assert load("reference_lock_summary")["both_different_8"]["standard_matches_3"] == 47
