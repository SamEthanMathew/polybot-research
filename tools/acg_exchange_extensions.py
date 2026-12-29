"""Late replay and editable-seed diagnostics for the matched 122-pair cohort."""

import argparse
from collections import Counter
from statistics import median

if __package__:
    from . import acg_editable_runs as e
    from . import acg_exchange as x
    from . import acg_immediate_runs as immediate
else:
    import acg_editable_runs as e
    import acg_exchange as x
    import acg_immediate_runs as immediate

s = x.s
STAGES = ("opening", "last_8", "last_3", "last_1")


def parse_late(path, pairs, arms):
    data = s.read(path)
    name, T = data["name"], data["T"]
    assert path == x.OUT / f"late-{name}.json"
    assert data["developmentHash"] == s.digest(x.release.DEV)
    assert data["archive"] == s.digest(x.HISTORY / f"swap-{name}.json")
    assert data["script"] == s.digest(s.JS.with_name("acg_late.mjs"))
    assert data["plan"] == s.digest(x.release.PLAN.with_name("late-plan.md"))
    steps = 0
    locks = {}
    rows = []
    for r in data["results"]:
        k = (name, r["seed"], r["worker"])
        assert r["b"] == pairs[k]["b"]
        for j, a in enumerate(x.ARMS):
            assert (*k, a) not in locks
            locks[*k, a] = r["locks"][j]
            assert set(locks[*k, a]) == {"1", "3", "8"}
        cuts = [r["b"], T - 8000, T - 3000, T - 1000]
        assert [u["cut"] for u in r["stages"]] == cuts
        for stage, u in zip(STAGES, r["stages"], strict=True):
            assert u["d"] >= 0 and 0 <= u["angle"] <= 180 and u["speed"] >= 0
            if stage == "opening":
                assert u["d"] == pairs[k]["position"] and u["angle"] == pairs[k]["heading"]
            assert len(u["trials"]) == 4
            assert {(t["receiver"], t["donor"]) for t in u["trials"]} == {(a, b) for a in x.ARMS for b in x.ARMS}
            for q in u["trials"]:
                receiver = q["receiver"]
                donor = q["donor"]
                own = arms[*k, receiver]
                assert own["base_ms"] == T and u["cut"] < own["finish_ms"]
                f = q["finish"]
                stop = f or T + 2000
                assert u["cut"] < stop <= T + 2000
                steps += stop
                edit = q["change"]
                if edit is None:
                    assert f == own["finish_ms"] and q["digest"] == own["input_sha256"]
                else:
                    assert q["digest"] != own["input_sha256"]
                    assert 0 <= edit < min(stop, own["finish_ms"]) - u["cut"]
                if receiver == donor:
                    assert edit is None
                    continue
                if stage == "opening":
                    assert f == pairs[k][donor]["cross"]
                rows.append(
                    dict(
                        track=name,
                        seed=k[1],
                        worker=k[2],
                        stage=stage,
                        cut_ms=u["cut"],
                        T=T,
                        receiver=receiver,
                        donor=donor,
                        own_ms=own["finish_ms"],
                        left_ms=own["finish_ms"] - u["cut"],
                        distance_m=u["d"],
                        heading_deg=u["angle"],
                        speed_mps=u["speed"],
                        same_checkpoint=int(u["cp"][0] == u["cp"][1]),
                        close=int(x.close(u)),
                        first_change_ms=edit,
                        changed=int(edit is not None),
                        cross_ms=f,
                        completed=int(f is not None),
                        own_gain_ms=s.gain(own),
                        cross_gain_ms=max(0, T - (f or T)),
                    )
                )
    assert data["ticks"] == steps
    return locks, rows, steps


def late_panel(rows):
    changes = [r for r in rows if r["changed"]]
    each = [r for r in rows if r["receiver"] == "standard"]
    counts = Counter()
    for r in rows:
        counts[x.key(r)] += r["completed"]
    return dict(
        n=len(rows),
        finishes=sum(r["completed"] for r in rows),
        changed=len(changes),
        changed_finishes=sum(r["completed"] for r in changes),
        changed_gains=sum(r["cross_gain_ms"] > 0 for r in changes),
        changed_faster=sum((r["cross_ms"] or r["own_ms"]) < r["own_ms"] for r in changes),
        equal_time=sum(r["cross_ms"] == r["own_ms"] for r in rows),
        original_gains=sum(r["own_gain_ms"] > 0 for r in rows),
        retained=sum(r["cross_gain_ms"] > 0 and r["own_gain_ms"] > 0 for r in rows),
        near_finishes=sum(r["completed"] for r in rows if r["close"]),
        far_finishes=sum(r["completed"] for r in rows if not r["close"]),
        first_change_ms=median(r["first_change_ms"] for r in changes) if changes else None,
        unchanged=len(rows) - len(changes),
        remaining_ms=[
            min(r["left_ms"] for r in rows),
            median(r["left_ms"] for r in rows),
            max(r["left_ms"] for r in rows),
        ],
        same_checkpoint=sum(r["same_checkpoint"] for r in each),
        near=sum(r["close"] for r in each),
        pair_counts={i: list(counts.values()).count(i) for i in (0, 1, 2)},
        distance_m=x.interval([r["distance_m"] for r in each]),
        heading_deg=x.interval([r["heading_deg"] for r in each]),
        speed_mps=x.interval([r["speed_mps"] for r in each]),
        by_receiver={
            a: dict(
                n=sum(r["receiver"] == a for r in rows),
                finishes=sum(r["completed"] for r in rows if r["receiver"] == a),
                changed=sum(r["receiver"] == a for r in changes),
                changed_finishes=sum(r["completed"] for r in changes if r["receiver"] == a),
            )
            for a in x.ARMS
        },
    )


def late(write):
    pairs, arms = x.release.source()
    rows = []
    locks = {}
    total = 0
    for t in s.DEV:
        new, part, steps = parse_late(x.OUT / f"late-{t}.json", pairs, arms)
        rows.extend(part)
        locks.update(new)
        total += steps
    assert len(rows) == 976 and len(locks) == 244
    assert [sum(locks[*k, "standard"][str(h)] != locks[*k, "once"][str(h)] for k in pairs) for h in x.DURATIONS] == [
        106,
        122,
        122,
    ]
    panels = {
        t: {
            stage: late_panel([r for r in rows if t in ("all", r["track"]) and r["stage"] == stage]) for stage in STAGES
        }
        for t in ["all", *s.DEV]
    }
    panels["steps"] = total
    x.record("late_cases.csv", rows, write)
    x.record("late_summary.json", panels, write)
    return locks


def pool_audit(r):
    audit = r["centres"]
    first = next((c["a"] for c in audit if c["changed"]), None)
    return dict(
        first_change_ms=first,
        decisions=len(audit),
        donor_slots=64 * len(audit),
        changed_slots=sum(c["changed"] for c in audit),
        unique_in_pool=sum(c["unique"] for c in audit),
        donor_chosen=sum(c["seeded"] for c in audit),
        novel_applied=sum(c["new_used"] for c in audit),
        mutated_applied=sum(c["edited_used"] for c in audit),
        novel_mutated_applied=sum(c["new_used"] and c["edited_used"] for c in audit),
        donor_novel=sum(c["novel"] for c in audit),
        donor_mutated=sum(c["mutated"] for c in audit),
        novel_mutated=sum(c["mutated"] and c["novel"] for c in audit),
    )


def editable_panel(rows):
    table = x.paired_counts([r["editable_complete"] for r in rows], [r["standard_complete"] for r in rows])
    table["ties"] = table["both"] + table["neither"]
    table["deadline"] = sum(not r["released"] for r in rows)
    totals = {
        tag: sum(x[tag] for x in rows)
        for tag in (
            "decisions",
            "donor_slots",
            "changed_slots",
            "unique_in_pool",
            "donor_chosen",
            "novel_applied",
            "mutated_applied",
            "novel_mutated_applied",
            "donor_novel",
            "donor_mutated",
            "novel_mutated",
        )
    }
    incidence = {
        tag: sum(r[tag] > 0 for r in rows)
        for tag in (
            "changed_slots",
            "donor_chosen",
            "donor_novel",
            "novel_mutated",
            "novel_applied",
            "novel_mutated_applied",
        )
    }
    arms = {
        arm: dict(steps=sum(r[f"{arm}_steps"] for r in rows), **x.gain_stats([r[f"{arm}_gain_ms"] for r in rows]))
        for arm in ("standard", "editable")
    }
    return dict(
        completion=table,
        counts=totals,
        runs_with=incidence,
        arms=arms,
        retained=x.benefit([r["editable_gain_ms"] - r["standard_gain_ms"] for r in rows]),
    )


def editable(write, locks, driver):
    pairs, arms = x.release.source()
    raw, jobs = x.load_study(driver)
    assert jobs == driver.schedule(pairs, arms)
    target = (0, "immediate") if driver is immediate else (3000, "exchange")
    base, bjobs = x.load_study(x.release)
    matched = {}
    for r, job in zip(base, bjobs, strict=True):
        if r["h"]:
            k = job[:3]
            donor = r["receiver"] if r["mode"] == "own" else x.ARMS[1 - x.ARMS.index(r["receiver"])]
            assert r["lock_sha256"] == locks[*k, donor][str(r["h"] // 1000)]
        if job[-2:] == target:
            assert not r["control"] and job not in matched
            matched[job] = r
    assert set(matched) == set(jobs)
    rows = []
    for r, job in zip(raw, jobs, strict=True):
        driver.verify(r, job, pairs, arms)
        baseline = matched[job]
        e.compare(r, baseline)
        audit = pool_audit(r)
        assert audit["novel_mutated"] <= audit["donor_novel"] <= audit["donor_chosen"] <= audit["decisions"]
        assert audit["unique_in_pool"] <= audit["changed_slots"] <= audit["donor_slots"]
        rows.append(
            dict(
                track=job[0],
                seed=job[1],
                worker=job[2],
                receiver=job[3],
                b=r["b"],
                T=r["base_ms"],
                stream=r["stream"],
                released=int(r["release"] is not None),
                standard_complete=int(x.outcome(baseline)),
                standard_ms=baseline["finish_ms"],
                standard_steps=baseline["ticks"],
                standard_gain_ms=s.gain(baseline),
                editable_complete=int(x.outcome(r)),
                editable_ms=r["finish_ms"],
                editable_steps=r["ticks"],
                editable_gain_ms=s.gain(r),
                **audit,
            )
        )
    by_track = {t: editable_panel([r for r in rows if r["track"] == t]) for t in s.DEV}
    directions = {a: editable_panel([r for r in rows if r["receiver"] == a]) for a in x.ARMS}
    summary = dict(
        all=editable_panel(rows), by_track=by_track, by_receiver=directions, lock_checks=sum(r["h"] > 0 for r in base)
    )
    assert len(rows) == 244 and summary["lock_checks"] == 1464
    x.record(f"{driver.PHASE}_cases.csv", rows, write)
    x.record(f"{driver.PHASE}_summary.json", summary, write)
    return {(*x.key(r), r["receiver"]): r for r in rows}


def compare_policies(write, locks):
    delayed = editable(write, locks, e)
    early = editable(write, locks, immediate)
    assert early.keys() == delayed.keys()
    for k in early:
        for column in ("b", "T", "stream"):
            assert early[k][column] == delayed[k][column]

    def difference(r):
        return r["editable_complete"] - r["standard_complete"]

    result = {
        "cases": len(early),
        "immediate_minus_delayed_pp": 100
        * sum(difference(early[k]) - difference(delayed[k]) for k in early)
        / len(early),
        "transitions": {
            i: {j: sum(difference(early[k]) == i and difference(delayed[k]) == j for k in early) for j in (-1, 0, 1)}
            for i in (-1, 0, 1)
        },
    }
    x.record("edit_comparison.json", result, write)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--late-only", action="store_true")
    args = parser.parse_args()
    locks = late(args.write)
    if not args.late_only:
        compare_policies(args.write, locks)


if __name__ == "__main__":
    main()
