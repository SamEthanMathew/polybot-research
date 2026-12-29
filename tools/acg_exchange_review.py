"""Recompute the explicitly exploratory controls requested in internal review."""

import argparse
from collections import Counter, defaultdict
from statistics import mean, median

if __package__:
    from . import acg_clock_audit as pool
    from . import acg_clock_runs as clock
    from . import acg_cut_runs as cuts
    from . import acg_deadline_runs as deadline
    from . import acg_exchange as x
    from . import acg_exchange_extensions as ext
    from . import acg_first_empty as empty
    from . import acg_first_offers as offers
else:
    import acg_clock_audit as pool
    import acg_clock_runs as clock
    import acg_cut_runs as cuts
    import acg_deadline_runs as deadline
    import acg_exchange as x
    import acg_exchange_extensions as ext
    import acg_first_empty as empty
    import acg_first_offers as offers

s = x.s
OUT = x.OUT
ARMS = x.ARMS
TIMES = (0, 3000)
CATEGORIES = ("deadline", "first_empty", "later_empty", "limit", "finish")


def group(rows, compute):
    assert rows
    return {
        "all": compute(rows),
        **{t: compute([r for r in rows if r["track"] == t]) for t in s.DEV},
        **{a: compute([r for r in rows if r["receiver"] == a]) for a in ARMS},
    }


def check_final_decision(row):
    """Require the committed decision trace to reach the recorded end frame."""
    path = row["path"]
    end = row["end_frame"]
    if not path:
        assert row["terminal"] == "deadline" and end == row["prefix_ticks"]
    elif row["terminal"] == "no_candidate":
        assert path[-1]["index"] == -1 and end == path[-1]["a"]
    else:
        assert path[-1]["index"] >= 0
        assert path[-1]["a"] < end <= min(path[-1]["a"] + 1000, row["base_ms"] + 300)
    if row["finish_ms"] is not None:
        assert row["terminal"] == "finish" and row["finish_ms"] == end


def stop(r):
    if r["terminal"] == "no_candidate":
        assert r["path"][-1]["index"] == -1
        return "first_empty" if len(r["path"]) == 1 else "later_empty"
    assert r["terminal"] in CATEGORIES
    return r["terminal"]


def assignment(r):
    return {k: r[k] for k in ("track", "seed", "worker", "receiver")}


def compare(rows, first, second):
    return x.paired_counts([r[first] for r in rows], [r[second] for r in rows])


def describe(rows, policy):
    return dict(
        finished=sum(r[policy] for r in rows),
        **x.gain_stats([r[f"{policy}_gain_ms"] for r in rows]),
        steps=sum(r[f"{policy}_steps"] for r in rows),
    )


def policy_delta(rows, first, second):
    return dict(
        completion=compare(rows, first, second),
        gain=x.benefit([r[f"{first}_gain_ms"] - r[f"{second}_gain_ms"] for r in rows]),
    )


def metrics(name, r):
    return {
        name: int(x.outcome(r)),
        f"{name}_ms": r["finish_ms"],
        f"{name}_gain_ms": s.gain(r),
        f"{name}_steps": r["ticks"],
    }


def breakdown(rows):
    result = dict(pair=compare(rows, "own", "exchange"), exchange_vs_immediate=compare(rows, "exchange", "immediate"))
    for arm in ("own", "exchange"):
        counts = Counter(r[arm + "_category"] for r in rows)
        result[arm] = {
            **{k: counts[k] for k in CATEGORIES},
            "committed": len(rows) - counts["first_empty"] - counts["deadline"],
        }
    return result


def recovery_diagnostics():
    """Two assignments under matched remaining time, grouped using the actual exchanged state."""
    p, a = x.release.source()
    data = x.profiles(p, a)
    checkpoints = s.read(s.AUDIT / "replay.json")["tracks"]
    records = {clock.key(r): r for r in s.read(OUT / "release.json")["rows"] if not r["control"]}
    assert len(records) == 1708
    rows = []
    for k in sorted(p):
        for j, arm in enumerate(ARMS):
            free = records[*k, arm, 0, "immediate"]
            for h in x.DURATIONS:
                own = records[*k, arm, h * 1000, "own"]
                other = records[*k, arm, h * 1000, "exchange"]
                for r in (free, own, other):
                    check_final_decision(r)
                    assert r["stream"] == free["stream"] and r["prefix_sha256"] == free["prefix_sha256"]
                released = other["release"] is not None
                z = data[*k, ARMS[1 - j]][h]
                committed = bool(other["path"] and other["path"][0]["index"] >= 0)
                inferred = None
                if stop(other) == "first_empty":
                    d = other["path"][0]
                    assert d["steps"] % 129 == 0 and 0 < d["steps"] // 129 < 4000
                    inferred = d["a"] + d["steps"] // 129
                    assert inferred - 2001 in checkpoints[k[0]]["tas"][-1]["crossings"]
                rows.append(
                    dict(
                        **assignment(free),
                        b=free["b"],
                        seconds=h,
                        immediate=int(x.outcome(free)),
                        own=int(x.outcome(own)),
                        exchange=int(x.outcome(other)),
                        own_category=stop(own),
                        exchange_category=stop(other),
                        committed=int(committed),
                        original_crossing_plus_2001=inferred,
                        proximity=("near" if x.close(z) else "outside") if released else "expired",
                        changed=int(own["lock_sha256"] != other["lock_sha256"]),
                    )
                )
    assert len(rows) == 732
    return rows


def diagnostics(write):
    data = recovery_diagnostics()
    result = {}
    for h in x.DURATIONS:
        rows = [r for r in data if r["seconds"] == h]
        part = group(rows, breakdown)
        part["groups"] = {}
        for g in ("near", "outside", "expired"):
            sub = [r for r in rows if r["proximity"] == g]
            if not sub:
                continue
            part["groups"][g] = breakdown(sub)
            acted = [r for r in sub if r["committed"]]
            if acted:
                part["groups"][g]["after_commitment"] = breakdown(acted)
        part["changed"] = breakdown([r for r in rows if r["changed"]])
        part["immediate"] = sum(r["immediate"] for r in rows)
        result[h] = part
    assert result[3]["groups"]["near"]["pair"]["first_only"] == 63
    assert result[8]["groups"]["outside"]["exchange"]["first_empty"] == 140
    assert result[8]["all"]["exchange"]["committed"] == 98
    x.record("handoffs.csv", data, write)
    x.record("handoff_summary.json", result, write)
    prefix_sensitivity(data, write)
    changed_reference_sensitivity(data, write)
    locks = reference_lock_sensitivity(data, write)
    same_donor(data, write, locks)


def changed_reference_sensitivity(handoffs, write):
    """Restrict to pairs where neither solution copies the starting suffix."""
    pairs, _ = x.release.source()
    selected = {k for k, v in pairs.items() if v["standard"]["changed"] and v["once"]["changed"]}
    assert len(selected) == 103
    result = {}
    for h in (3, 8):
        rows = [r for r in handoffs if r["seconds"] == h and x.key(r) in selected]
        assert len(rows) == 206
        result[str(h)] = compare(rows, "own", "exchange")
    result["change_pp"] = result["8"]["difference_pp"] - result["3"]["difference_pp"]
    assert round(result["change_pp"], 1) == 54.4
    x.record("changed_reference_summary.json", result, write)


def reference_lock_sensitivity(handoffs, write):
    """Compare each planned playback with a reference-matching lock in its track and cut."""
    pairs, arms = x.release.source()
    entries = {clock.key(r): r for r in s.read(OUT / "release.json")["rows"] if not r["control"]}
    starts = {}
    for k, pair in pairs.items():
        standard = arms[*k, "standard"]
        assert standard["first_changed"] < 0 or standard["first_changed"] >= pair["b"]
        for h in x.DURATIONS:
            first = standard["first_changed"]
            if first == -1 or first >= pair["b"] + 1000 * h:
                lock = entries[*k, "standard", 1000 * h, "own"]["lock_sha256"]
                key = (k[0], pair["b"], h)
                prior = starts.setdefault(key, lock)
                assert prior == lock
    assert len(starts) == 7 * len(x.DURATIONS)
    rows = []
    for k, pair in sorted(pairs.items()):
        for h in x.DURATIONS:
            reference = starts[k[0], pair["b"], h]
            own = [entries[*k, arm, 1000 * h, "own"]["lock_sha256"] for arm in ARMS]
            rows.append(
                dict(
                    track=k[0],
                    seed=k[1],
                    worker=k[2],
                    b=pair["b"],
                    seconds=h,
                    standard_matches=int(own[0] == reference),
                    once_matches=int(own[1] == reference),
                )
            )
    summary = {}
    for h in x.DURATIONS:
        block = [r for r in rows if r["seconds"] == h]
        summary[str(h)] = {
            group: dict(
                n=len(members),
                standard=sum(r["standard_matches"] for r in members),
                once=sum(r["once_matches"] for r in members),
            )
            for group, members in [("all", block), *[(t, [r for r in block if r["track"] == t]) for t in s.DEV]]
        }
    assert summary["3"]["all"] == dict(n=122, standard=121, once=0)
    assert summary["8"]["all"] == dict(n=122, standard=74, once=0)
    selected = {
        (r["track"], r["seed"], r["worker"])
        for r in rows
        if r["seconds"] == 8 and not r["standard_matches"] and not r["once_matches"]
    }
    block = [r for r in handoffs if r["seconds"] == 8 and x.key(r) in selected]
    assert len(selected) == 48 and len(block) == 96
    summary["both_different_8"] = compare(block, "own", "exchange")
    assert (summary["both_different_8"]["first"], summary["both_different_8"]["second"]) == (85, 11)
    shorter = [r for r in rows if r["seconds"] == 3 and (r["track"], r["seed"], r["worker"]) in selected]
    summary["both_different_8"]["standard_matches_3"] = sum(r["standard_matches"] for r in shorter)
    assert len(shorter) == 48 and summary["both_different_8"]["standard_matches_3"] == 47
    same_pairs_3 = [r for r in handoffs if r["seconds"] == 3 and x.key(r) in selected]
    summary["both_different_8"]["three_seconds"] = compare(same_pairs_3, "own", "exchange")
    assert (
        summary["both_different_8"]["three_seconds"]["first"],
        summary["both_different_8"]["three_seconds"]["second"],
    ) == (85, 47)
    x.record("reference_locks.csv", rows, write)
    x.record("reference_lock_summary.json", summary, write)
    return rows


def same_donor(handoffs, write, locks):
    """Exploratory comparison of two prefixes after the same donor controls."""
    assert len(handoffs) == len({(*x.key(r), r["receiver"], r["seconds"]) for r in handoffs}) == 732
    entries = {clock.key(r): r for r in s.read(OUT / "release.json")["rows"] if not r["control"]}
    paired = []
    for row in handoffs:
        track, seed, worker = x.key(row)
        receiver = row["receiver"]
        donor = ARMS[1 - ARMS.index(receiver)]
        h = 1000 * row["seconds"]
        other = entries[track, seed, worker, receiver, h, "exchange"]
        own = entries[track, seed, worker, donor, h, "own"]
        assert other["b"] == own["b"] and other["stream"] == own["stream"]
        assert other["lock_sha256"] == own["lock_sha256"] and other["draws"] == own["draws"]
        for a, b in zip(other["path"], own["path"], strict=False):
            assert (a["a"], a["draws"]) == (b["a"], b["draws"])
        paired.append(
            dict(
                track=track,
                seed=seed,
                worker=worker,
                receiver=receiver,
                donor=donor,
                seconds=row["seconds"],
                proximity=row["proximity"],
                donor_finish=int(x.outcome(own)),
                other_finish=int(x.outcome(other)),
            )
        )
    summary = {}
    for h in x.DURATIONS:
        block = [r for r in paired if r["seconds"] == h]
        assert len(block) == 244
        summary[h] = {}
        for label in ("near", "outside", "expired"):
            rows = [r for r in block if r["proximity"] == label]
            if rows:
                summary[h][label] = compare(rows, "donor_finish", "other_finish")
    assert [summary[3]["near"][k] for k in ("both", "first_only", "second_only", "neither")] == [126, 64, 11, 15]
    by_lock = {(r["track"], r["seed"], r["worker"], r["seconds"]): r for r in locks}
    for flag, label in ((1, "near_reference"), (0, "near_changed")):
        rows = [
            r
            for r in paired
            if r["seconds"] == 3
            and r["proximity"] == "near"
            and by_lock[r["track"], r["seed"], r["worker"], 3][r["donor"] + "_matches"] == flag
        ]
        summary[3][label] = compare(rows, "donor_finish", "other_finish")
    assert [summary[3]["near_reference"][k] for k in ("n", "first_only", "second_only")] == [107, 31, 4]
    assert [summary[3]["near_changed"][k] for k in ("n", "first_only", "second_only")] == [109, 33, 7]
    x.record("donor_pairs.csv", paired, write)
    x.record("donor_summary.json", summary, write)


def prefix_sensitivity(data, write):
    """Keep both directions of every pair when varying the prefix weights."""
    pairs, _ = x.release.source()
    grouped = defaultdict(list)
    for r in data:
        key = x.key(r)
        k = (key[0], r["b"], pairs[key]["prefix"][0])
        grouped[k].append(r)
    assert ARMS[0] == "standard" and len(grouped) == 7
    values = []
    for (track, cut, prefix), rows in sorted(grouped.items()):
        row = dict(track=track, b=cut, standard_prefix=prefix)
        assert len(rows) % 6 == 0
        row["pairs"] = len(rows) // 6
        for h in x.DURATIONS:
            subset = [r for r in rows if r["seconds"] == h]
            match = compare(subset, "own", "exchange")
            assert match["n"] == len({(*x.key(r), r["receiver"]) for r in subset}) == 2 * row["pairs"]
            for field in ("first", "second", "difference_pp"):
                row[f"{field}_{h}"] = match[field]
        row["change_pp"] = row["difference_pp_8"] - row["difference_pp_3"]
        values.append(row)
    assert sum(r["pairs"] for r in values) == 122
    overall = sum(r["change_pp"] * r["pairs"] for r in values) / 122
    assert abs(overall - 100 * 123 / 244) < 1e-10
    for r in values:
        r["without_pp"] = (122 * overall - r["pairs"] * r["change_pp"]) / (122 - r["pairs"])
    x.record("standard_prefixes.csv", values, write)
    x.record("prefix_weights.json", dict(equal_prefix_pp=mean(r["change_pp"] for r in values), all_pp=overall), write)


def stop_analysis(write):
    """Distinguish an early exit in the first action from one in its lookahead."""
    empty.run(False, 1)
    items = s.read(OUT / "stops.json")["rows"]
    by_case = []
    for r in items:
        initial = r["initial"]
        q = r["stops"]
        late = sum(d["n"] for d in q if d["late"])
        delta = [d["at"] - initial["at"] for d in q]
        by_case.append(
            dict(
                **assignment(r),
                b=r["b"],
                at=initial["at"],
                early=int(initial["late"]),
                n=sum(d["n"] for d in q),
                late=late,
                within_action=sum(d["n"] for d in q if d["at"] - initial["at"] <= 1000),
                min_ticks=min(delta, default=None),
                max_ticks=max(delta, default=None),
                steps=r["ticks"],
            )
        )

    def summarize(rows):
        n = sum(r["n"] for r in rows)
        samples = [r for r in rows if r["n"]]
        assert n == 129 * len(samples)
        return dict(
            early=sum(r["early"] for r in rows),
            pools=len(samples),
            candidates=n,
            late=sum(r["late"] for r in samples),
            same_stop=sum(r["min_ticks"] == r["max_ticks"] for r in samples),
            action=sum(r["max_ticks"] <= 1000 for r in samples),
            follow=sum(r["min_ticks"] > 1000 for r in samples),
            min_ticks=min(r["min_ticks"] for r in samples),
            max_ticks=max(r["max_ticks"] for r in samples),
            steps=sum(r["steps"] for r in rows),
        )

    x.record("stop_cases.csv", by_case, write)
    x.record("stop_summary.json", group(by_case, summarize), write)


def load_audit(driver, jobs):
    raw = s.read(OUT / f"{driver.PHASE}.json")
    assert raw["hashes"] == {str(p.relative_to(s.ROOT)): s.digest(p) for p in driver.EXTRA}
    assert jobs == x.manifest(driver.PHASE, raw["manifest_sha256"])
    assert len(raw["rows"]) == len(jobs) == len(set(jobs))
    return raw


def original_pairs(pairs, arms, job, data):
    """Read the original cuts, preserving their original order for comparisons."""
    history = data[job]
    t = arms[*job, "standard"]["base_ms"]
    assert [r["cut"] for r in history["stages"]] == [pairs[job]["b"], t - 8000, t - 3000, t - 1000]
    for label, r in zip(ext.STAGES, history["stages"], strict=True):
        for q in r["trials"]:
            if q["receiver"] != q["donor"]:
                yield (r["cut"], q["receiver"]), (label, q)


def original_checks(rows):
    out = {}
    for stage in ext.STAGES:
        block = [r for r in rows if r["stage"] == stage]
        assert len(block) == 244
        policies = {}
        for name in ("exchange", "hold", "throttle"):
            f = name + "_ms"
            changed = [r for r in block if r[name + "_changed"]]
            policies[name] = dict(
                finished=sum(r[name] for r in block),
                tighter=sum(r[f] is not None and r[f] <= r["T"] + 300 for r in block),
                changed=len(changed),
                changed_finish=sum(r[name] for r in changed),
                faster=sum(r[f] is not None and r[f] < r["own_ms"] for r in block),
                gained=sum(r[f] is not None and r[f] < r["T"] for r in block),
                by_receiver={a: sum(r[name] for r in block if r["receiver"] == a) for a in ARMS},
            )
            if name != "exchange":
                policies["exchange_vs_" + name] = compare(block, "exchange", name)
        assert policies["exchange"]["changed"] == 244
        out[stage] = policies
    return out


def cut_analysis(write):
    pairs, arms = x.release.source()
    jobs, prior = cuts.schedule(pairs)
    raw = load_audit(cuts, jobs)
    controls = []
    masks = []
    for k, r in zip(jobs, raw["rows"], strict=True):
        cuts.verify(r, k, pairs, arms, prior)
        orig = dict(original_pairs(pairs, arms, k, prior))
        a, b = r["openings"]
        masks.append(
            dict(
                track=k[0],
                seed=k[1],
                worker=k[2],
                b=r["b"],
                speed_a=a["speed"],
                speed_b=b["speed"],
                speed_gap=abs(a["speed"] - b["speed"]),
                fd_speed_a=a["fdSpeed"],
                fd_speed_b=b["fdSpeed"],
                fd_gap=r["fdGap"],
                same_contacts=int(a["contact"] == b["contact"]),
                wheels_a=sum(a["contact"]),
                wheels_b=sum(b["contact"]),
                **{f"changed_{h}": n for h, n in zip(x.DURATIONS, r["changed"], strict=True)},
            )
        )
        baseline = {}
        for q in r["trials"]:
            assert "recording" not in q
            baseline[q["cut"], q["receiver"], q["policy"]] = q
        for (cut, receiver), (stage, original) in orig.items():
            row = dict(
                track=k[0],
                seed=k[1],
                worker=k[2],
                receiver=receiver,
                T=r["T"],
                stage=stage,
                cut=cut,
                own_ms=arms[*k, receiver]["finish_ms"],
                exchange=int(original["finish"] is not None),
                exchange_ms=original["finish"],
                exchange_changed=int(original["change"] is not None),
            )
            for policy in ("hold", "throttle"):
                v = baseline[cut, receiver, policy]
                row.update(
                    {
                        policy: int(x.outcome(v)),
                        policy + "_ms": v["finish_ms"],
                        policy + "_changed": int(v["change"] is not None),
                    }
                )
            controls.append(row)
    assert len(controls) == 976
    assert raw["verified"] == sum(r["hold"] + r["throttle"] for r in controls)
    p = {x.key(r): r for r in masks}
    handoffs = recovery_diagnostics()
    differences = {}
    for h in x.DURATIONS:
        col = f"changed_{h}"
        counts = [r[col] for r in masks]
        midpoint = median(counts)
        assignments = [r for r in handoffs if r["seconds"] == h]
        assert all((p[x.key(r)][col] > 0) == bool(r["changed"]) for r in assignments)
        low = [r for r in assignments if p[x.key(r)][col] <= midpoint]
        high = [r for r in assignments if p[x.key(r)][col] > midpoint]
        differences[h] = dict(
            **x.interval(counts),
            zero=counts.count(0),
            minimum=min(counts),
            maximum=max(counts),
            at_most_median=breakdown(low),
            above_median=breakdown(high),
        )
    physical = {
        f: x.interval([r[f] for r in masks])
        for f in ("speed_a", "speed_b", "speed_gap", "fd_speed_a", "fd_speed_b", "fd_gap")
    }
    physical.update(
        same_contacts=sum(r["same_contacts"] for r in masks),
        ground_all=sum(r["wheels_a"] == r["wheels_b"] == 4 for r in masks),
    )
    result = dict(
        opening=physical,
        differences=differences,
        controls=original_checks(controls),
        steps=sum(r["ticks"] for r in raw["rows"]),
        trials=len(controls) * 2,
        verified=raw["verified"],
    )
    x.record("cut_controls.csv", controls, write)
    x.record("opening_measures.csv", masks, write)
    x.record("cut_summary.json", result, write)


def audit_pool(job, r, original, pairs):
    pool.verify(r, job, original, pairs)
    by_index = r["checks"]
    counts = {
        "base": [d["new_used"] for d in original["centres"]],
        "clock": [d["outsideClock"] for d in by_index],
        "both": [d["neither"] for d in by_index],
        "mutated": [d["neither"] and c["edited_used"] for d, c in zip(by_index, original["centres"], strict=True)],
    }
    assert len(counts["base"]) == len(original["path"])
    output = dict(
        **assignment(r),
        seconds=job[4] // 1000,
        b=r["b"],
        decisions=len(by_index),
        diagnostic_steps=r["ticks"],
        same_suffix=int(not pairs[job[:3]][clock.partner(job)]["changed"]),
        first_changed_pool=next((d["a"] for d in by_index if d["different"]), None),
        ordinary_unchanged_first=int(bool(by_index) and original["centres"][0]["changed"] == 0),
    )
    for key, vector in counts.items():
        output["outside_" + key] = sum(vector)
        output["first_" + key] = next((i for i, t in enumerate(vector) if t), None)
    assert output["outside_both"] <= min(output["outside_base"], output["outside_clock"])
    assert not output["same_suffix"] or (output["outside_both"] == 0 and output["first_changed_pool"] is None)
    return output


def pool_stats(rows):
    result = dict(
        n=len(rows),
        decisions=sum(r["decisions"] for r in rows),
        steps=sum(r["diagnostic_steps"] for r in rows),
        unchanged_first=sum(r["ordinary_unchanged_first"] for r in rows),
    )
    for name in ("base", "clock", "both", "mutated"):
        seen = [r[f"first_{name}"] for r in rows if r[f"first_{name}"] is not None]
        result[name] = dict(
            first=seen.count(0),
            ever=len(seen),
            median_delay_s=median(seen) if seen else None,
            total=sum(r[f"outside_{name}"] for r in rows),
        )
    return result


def candidate_sets(write):
    pairs, arms = x.release.source()
    jobs = clock.schedule(pairs, arms)
    raw = load_audit(pool, jobs)
    _, previous = clock.comparisons()
    data = {k: audit_pool(k, r, previous[k], pairs) for k, r in zip(jobs, raw["rows"], strict=True)}
    results = {}
    for h in TIMES:
        selected = [r for k, r in data.items() if k[4] == h]
        section = group(selected, pool_stats)
        for flag, label in ((True, "same_suffix"), (False, "different_suffix")):
            section[label] = pool_stats([r for r in selected if r["same_suffix"] == flag])
        assert section["all"]["n"] == 244 and section["same_suffix"]["n"] == 19
        assert section["same_suffix"]["base"]["ever"] == 19
        assert section["all"]["base"]["ever"] == 229 and section["all"]["base"]["first"] == (108 if h else 10)
        results[h // 1000] = section
    x.record("pool_choices.csv", list(data.values()), write)
    x.record("pool_summary.json", results, write)
    return data


def editing_counts(rows):
    return dict(
        n=len(rows),
        arms={name: describe(rows, name) for name in ("base", "clock", "partner")},
        partner_minus_clock=policy_delta(rows, "partner", "clock"),
        clock_minus_base=policy_delta(rows, "clock", "base"),
        partner_minus_base=policy_delta(rows, "partner", "base"),
        identical_pool=sum(r["first_changed_pool"] is None for r in rows),
        partner_only=sum(r["outside_both"] > 0 for r in rows),
        clock_vs_base_new=sum(r["clock_vs_base"] > 0 for r in rows),
    )


def opportunity_counts(rows):
    return dict(
        n=len(rows),
        offered=sum(r["distinct"] > 0 for r in rows),
        viable=sum(r["finite"] > 0 for r in rows),
        preferred_to_aligned=sum(r["beatsAligned"] > 0 for r in rows),
        shared_minimum=sum(r["sharedMinimum"] for r in rows),
        exclusive_minimum=sum(r["exclusiveMinimum"] for r in rows),
        chosen=sum(r["chosenExclusive"] for r in rows),
        aligned_chosen=sum(r["index"] == 0 for r in rows),
        aligned_eligible=sum(r["alignedSurvived"] for r in rows),
        distinct_actions=sum(r["distinct"] for r in rows),
        finite_actions=sum(r["finite"] for r in rows),
        better_actions=sum(r["beatsAligned"] for r in rows),
        steps=sum(r["ticks"] for r in rows),
    )


def pool_opportunities(write):
    data = offers.run(False, 1)
    counts = {}
    for h in TIMES:
        block = [r for r in data if r["h"] == h]
        counts[h // 1000] = group(block, opportunity_counts)
        overall = counts[h // 1000]["all"]
        assert overall["n"] == 244 and overall["chosen"] == (74 if h else 1)
        assert overall["chosen"] <= overall["preferred_to_aligned"] <= overall["viable"] <= overall["offered"]
    x.record("first_opportunities.csv", data, write)
    x.record("offer_summary.json", counts, write)


def editing_control(write, choices):
    pairs, arms = x.release.source()
    rows, jobs = x.load_study(clock)
    assert clock.schedule(pairs, arms) == jobs
    base, other = clock.comparisons()
    data = []
    for r, k in zip(rows, jobs, strict=True):
        clock.verify(r, k, pairs, arms, base, other)
        check_final_decision(r)
        check_final_decision(base[k])
        check_final_decision(other[k])
        d = choices[k]
        assert r["firstPool"] == d["first_changed_pool"]
        if d["same_suffix"]:
            assert r["same_suffix"] and r["same_release"]
        data.append(
            dict(
                **assignment(r),
                b=r["b"],
                seconds=r["h"] // 1000,
                first_changed_pool=r["firstPool"],
                same_suffix=d["same_suffix"],
                same_release=int(r["same_release"]),
                outside_both=d["outside_both"],
                clock_vs_base=sum(c["new_used"] for c in r["centres"]),
                **metrics("base", base[k]),
                **metrics("partner", other[k]),
                **metrics("clock", r),
            )
        )
    results = {}
    for h in TIMES:
        selected = [r for r in data if r["seconds"] == h // 1000]
        section = group(selected, editing_counts)
        for flag, label in ((True, "same_suffix"), (False, "different_suffix")):
            section[label] = editing_counts([r for r in selected if r["same_suffix"] == flag])
        pos = section["same_suffix"]["partner_minus_clock"]
        assert pos["completion"]["both"] + pos["completion"]["neither"] == pos["gain"]["ties"] == 19
        assert section["all"]["n"] == 244
        results[h // 1000] = section
    x.record("timing_control.csv", data, write)
    x.record("timing_control_summary.json", results, write)


def paired_effects(rows):
    return dict(
        n=len(rows),
        pruned=describe(rows, "original"),
        unpruned=describe(rows, "new"),
        changed=policy_delta(rows, "new", "original"),
        first_committed=sum(r["committed"] for r in rows),
        stops=dict(Counter(r["category"] for r in rows)),
        exact_path_matches=sum(r["same_path"] for r in rows),
    )


def gap(rows):
    def pair(r):
        return x.key(r), r["receiver"]

    result = {}
    for h in (3, 8):
        for mode in ("own", "exchange"):
            v = [r for r in rows if r["seconds"] == h and r["mode"] == mode]
            result[f"{mode}_{h}"] = paired_effects(v)
        own = [r for r in rows if r["seconds"] == h and r["mode"] == "own"]
        exchanged = [r for r in rows if r["seconds"] == h and r["mode"] == "exchange"]
        assert len(own) == len(exchanged) == len(set(map(pair, own)))
        assert sorted(map(pair, own)) == sorted(map(pair, exchanged))
        for arm in ("new", "original"):
            result[f"{arm}_{h}"] = x.paired_counts(
                [r[arm] for r in sorted(own, key=pair)], [r[arm] for r in sorted(exchanged, key=pair)]
            )
    for policy in ("new", "original"):
        result[f"{policy}_change_pp"] = result[f"{policy}_8"]["difference_pp"] - result[f"{policy}_3"]["difference_pp"]
    return result


def check_draw_consistency(rows):
    """Check shared random streams even after an original run stopped."""
    draws = {}
    for row in rows:
        pair = row["track"], row["seed"], row["worker"]
        at_ticks = [(row["b"] + row["h"], row["draws"])]
        at_ticks.extend((step["a"] + 1000, step["draws"]) for step in row["path"])
        for tick, count in at_ticks:
            assert draws.setdefault((pair, tick), count) == count


def relaxed_deadlines(write):
    pairs, arms = x.release.source()
    rows, jobs = x.load_study(deadline)
    assert deadline.schedule(pairs, arms) == jobs
    check_draw_consistency(rows)
    prior = deadline.comparisons()
    table = []
    for r, k in zip(rows, jobs, strict=True):
        deadline.verify(r, k, pairs, arms, prior)
        v = prior[k]
        check_final_decision(r)
        check_final_decision(v)
        table.append(
            dict(
                **assignment(r),
                b=v["b"],
                seconds=v["h"] // 1000,
                mode=v["mode"],
                old_category=stop(v),
                category=stop(r),
                same_path=int(x.release.signed(r) == x.release.signed(v)),
                committed=int(bool(r["path"] and r["path"][0]["index"] >= 0)),
                **metrics("original", v),
                **metrics("new", r),
            )
        )
    effects = group(table, gap)
    eight = [r for r in table if r["seconds"] == 8 and r["mode"] == "exchange"]
    effects["by_previous"] = {c: paired_effects([r for r in eight if r["old_category"] == c]) for c in CATEGORIES}
    assert [effects["by_previous"][c]["n"] for c in CATEGORIES] == [6, 140, 49, 26, 23]
    effects["total_steps"] = sum(r["new_steps"] for r in table)
    assert abs(effects["all"]["original_change_pp"] - 100 * 123 / 244) < 1e-10
    x.record("deadline_cases.csv", table, write)
    x.record("deadline_summary.json", effects, write)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    names = ("handoffs", "stops", "cuts", "pools", "offers", "clock", "deadline")
    cli.add_argument("--only", nargs="+", choices=names)
    args = cli.parse_args()
    stages = args.only or names
    if "handoffs" in stages:
        diagnostics(args.write)
    if "stops" in stages:
        stop_analysis(args.write)
    if "cuts" in stages:
        cut_analysis(args.write)
    if "offers" in stages:
        pool_opportunities(args.write)
    if "pools" in stages or "clock" in stages:
        choices = candidate_sets(args.write)
        if "clock" in stages:
            editing_control(args.write, choices)
    if "deadline" in stages:
        relaxed_deadlines(args.write)


if __name__ == "__main__":
    main()
