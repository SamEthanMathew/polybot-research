"""Look up a full-pass retry policy, counting each assigned handoff once.

A pass record is fetched after the budget decision. Per-layout budgets never
pool. The unguarded arm has only the initial stream, so its lookup must prove
that no retry can be called before a comparison can be made.
"""

from __future__ import annotations

from collections import Counter
from itertools import chain, permutations

import acg_incumbent_audit as saved
import acg_playback_transitions as archive
import acg_retry_budget as budget
from acg_pair_outcomes import paired
from acg_report_io import OUT, actions, gains, read, require, sha

FOLDER = OUT / "restarts"
TRACKS = tuple(archive.TRACK_PAIRS)
ROUNDS = (0, 1, 2, 3)
STAGES = ("early", "first_action", "first_prediction", "later_empty", "limit", "finish")


def load():
    cases, original, disabled, stage = archive.paired_data()
    original = {k: original[k, 8000, "exchange"] for k in cases}
    disabled = {k: disabled[k, 8000, "exchange"] for k in cases}
    source, solutions = {}, {}
    for r in saved.read("acg-extension/development.json")["rows"]:
        k = (r["track"], r["seed"], r["worker"], r["scheme"])
        if k in original:
            require(r["verified"] and r["base_ms"] == original[k]["base_ms"], "prior solution")
            solutions[k] = r["finish_ms"]
            source[k] = r["base_ms"]
    require(set(solutions) == set(cases), "incomplete incumbents")
    prior = {
        k: (source[k], solutions[k], min(source[k], *[solutions[*k[:3], a] for a in archive.RECEIVERS])) for k in cases
    }
    bank = {i: {} for i in ROUNDS}
    evidence = {}
    acquisition = {}
    for phase in ("baseline", "fresh"):
        path = FOLDER / phase / "results.json"
        ledger = read(path)
        evidence[phase] = sha(path)
        jobs = ledger["jobs"]
        totals = Counter(jobs=len(jobs))
        for e in jobs:
            k, index = tuple(e["job"][:4]), e["job"][4]
            r, v = e["row"], e["verification"]
            require(k in original and k not in bank[index] and index == r["round"], "wrong assignment")
            bank[index][k] = r
            totals.update(
                successes=int(r["finish_ms"] is not None),
                pass_steps=r["ticks"],
                job_ms=e["wall_ms"],
                cpu_us=r["cpu_us"],
                internal_wall_ms=r["wall_ms"],
                immediate_replay=e["acquisition_verification_replay_ticks"],
                verifier_calls=e["acquisition_verifier_calls"] + (v["verifier_calls"] if v else 0),
                validation_replay=v["verification_replay_ticks"] if v else 0,
                strict_violations=int(bool(v and v["strict_violations"])),
            )
        totals["all_steps"] = totals["pass_steps"] + totals["immediate_replay"] + totals["validation_replay"]
        require(totals["all_steps"] == sum(budget.charge(e["row"]) for e in jobs), "direct replay accounting")
        acquisition[phase] = dict(totals)
    require(all(set(layer) == set(cases) for layer in bank.values()), "missing round")
    require(
        all(all(r[k] == bank[0][job][k] for k in r if k not in ("cpu_us", "wall_ms")) for job, r in original.items()),
        "original controls differ",
    )
    return bank, disabled, stage, prior, evidence, acquisition


def finished(row):
    return int(row["finish_ms"] is not None)


def blocked(k, i):
    raise ValueError(f"unguarded lookup cannot serve {k} in round {i}")


def operate(keys, bank, disabled, unguarded=False, direct=True, rounds=(1, 2, 3)):
    first = disabled if unguarded else bank[0]

    def fetch(k, i):
        return bank[i][k]

    return budget.allocation(
        {k: first[k] for k in keys}, blocked if unguarded else fetch, order=keys, direct=direct, rounds=rounds
    )


def retained(r, previous):
    t = r["finish_ms"]
    return max(0, previous - t) if t else 0


def wide_summary(rows, prior):
    return dict(
        n=len(rows),
        finishes=sum(finished(r) for r in rows.values()),
        stages=dict(sorted(Counter(r["terminal"] for r in rows.values()).items())),
        acted=sum(actions(r) > 0 for r in rows.values()),
        improvements={
            name: dict(
                count=sum(retained(r, prior[k][i]) > 0 for k, r in rows.items()),
                gain_ms=sum(retained(r, prior[k][i]) for k, r in rows.items()),
            )
            for i, name in enumerate(("T", "receiver", "best"))
        },
    )


def abridged(policy):
    calls = [(i, r) for q in policy["attempts"].values() for i, r in q]
    return dict(
        finishes=sum(finished(r) for i, r in calls),
        calls=len(calls),
        unused=policy["unused"],
        gain_ms=sum(gains(r) for i, r in calls),
    )


def sensitivity(keys, bank, disabled):
    rotations = []
    for order in (keys, list(reversed(keys))):
        for pos in range(len(order)):
            p = operate(order[pos:] + order[:pos], bank, disabled)
            rotations.append(abridged(p))
    trial_orders = {
        "".join(map(str, p)): abridged(operate(keys, bank, disabled, rounds=p)) for p in permutations(ROUNDS[1:])
    }
    pass_only = operate(keys, bank, disabled, direct=False)
    other = operate(keys, bank, disabled, direct=False, unguarded=True)
    return dict(
        visit_orders=len(rotations),
        visit_range={
            k: dict(low=min(r[k] for r in rotations), high=max(r[k] for r in rotations))
            for k in ("finishes", "calls", "unused", "gain_ms")
        },
        stream_orders=trial_orders,
        pass_only=dict(budget=pass_only["budget"], guarded=abridged(pass_only), unguarded=abridged(other)),
    )


def join_allocations(allocations):
    trials = {}
    logs = []
    for p in allocations:
        require(trials.keys().isdisjoint(p["attempts"]), "duplicate track job")
        trials.update(p["attempts"])
        logs.extend(p["decisions"])
    return dict(
        attempts=trials,
        decisions=logs,
        budget=sum(p["budget"] for p in allocations),
        unused=sum(p["unused"] for p in allocations),
    )


def assigned(keys, bank, policy, prior, stage):
    result = []
    for k in keys:
        tried = policy["attempts"][k]
        i, r = tried[-1]
        base = bank[0][k]
        t, own, best = prior[k]
        outcomes = [bank[idx][k] for idx in ROUNDS]
        lagged = bool(base["release"] and base["release"]["lag"] > 300)
        record = dict(
            track=k[0],
            seed=k[1],
            worker=k[2],
            receiver=k[3],
            stage=stage[k],
            T=t,
            receiver_ms=own,
            best_ms=best,
            reserve=budget.reserve(base),
            pass_count=len(tried),
            last_round=i,
            rounds_finished=sum(map(finished, outcomes)),
            any_finish=int(any(map(finished, outcomes))),
            any_new_action=int(any(actions(a) > 0 for a in outcomes[1:])),
            lag_screen_rejection=int(lagged),
            policy_finish_ms=r["finish_ms"],
            first_time_under_retries=int(finished(r) and not finished(base)),
            missed_opportunity=int(not finished(r) and any(map(finished, outcomes))),
            gain_over_T=retained(r, t),
            gain_over_receiver=retained(r, own),
            gain_over_best=retained(r, best),
            policy_steps=sum(budget.charge(z) for _, z in tried),
        )
        for idx, z in enumerate(outcomes):
            record.update(
                {
                    f"stream_{idx}": z["stream"],
                    f"time_{idx}": z["finish_ms"],
                    f"terminal_{idx}": z["terminal"],
                    f"actions_{idx}": actions(z),
                    f"steps_{idx}": budget.charge(z),
                }
            )
        result.append(record)
    return result


def performance(policy, prior, direct=True):
    branches = policy["attempts"]
    final = {k: v[-1][1] for k, v in branches.items()}
    calls = list(chain.from_iterable(branches.values()))
    spent = sum(budget.charge(r, direct) for i, r in calls)
    require(spent == policy["budget"] - policy["unused"], "batch cost")
    require(sum(finished(r) for k, r in final.items()) == sum(finished(r) for i, r in calls), "first-success stop")
    log = policy["decisions"]
    waves = {}
    left = policy["budget"]
    for w in ROUNDS:
        subset = [d for d in log if d["wave"] == w]
        charge = sum(q["cost"] for q in subset)
        left -= charge
        completed = {k: r for k, v in branches.items() for i, r in v if i == w and finished(r)}
        waves[str(w)] = dict(
            considered=len(subset),
            admitted=sum(x["admitted"] for x in subset),
            skipped=sum(not x["admitted"] for x in subset),
            charge=charge,
            remaining=left,
            finishes=len(completed),
            beat_T=sum(gains(r) > 0 for r in completed.values()),
            gain_ms=sum(gains(r) for r in completed.values()),
        )
    require(left == policy["unused"], "round accounting")
    return dict(
        **wide_summary(final, prior),
        calls=len(calls),
        budget=policy["budget"],
        spent=spent,
        pass_steps=sum(r["ticks"] for i, r in calls),
        unused=policy["unused"],
        waves=waves,
        affordable_with_no_sharing=sum(
            v[0][1]["terminal"] not in ("deadline", "finish")
            and budget.reserve(v[0][1]) - budget.charge(v[0][1]) >= budget.reserve(v[0][1])
            for v in branches.values()
        ),
    )


def record_summary(data, keys, bank, disabled, policy, other, prior):
    streams = {}
    primary = {k: policy["attempts"][k][-1][1] for k in keys}
    start = {k: bank[0][k] for k in keys}
    for i in ROUNDS:
        g = {k: bank[i][k] for k in keys}
        streams[str(i)] = dict(
            **wide_summary(g, prior),
            pass_steps=sum(r["ticks"] for r in g.values()),
            charged=sum(budget.charge(r) for r in g.values()),
            paired=paired((finished(g[k]), finished(start[k])) for k in keys),
        )
    groups = {}
    for name in STAGES:
        sub = [r for r in data if r["stage"] == name]
        groups[name] = dict(
            n=len(sub),
            new_actions=sum(r["any_new_action"] for r in sub),
            policy_tried=sum(r["pass_count"] > 1 for r in sub),
            policy_finish=sum(r["policy_finish_ms"] is not None for r in sub),
            policy_rescued=sum(r["first_time_under_retries"] for r in sub),
            retries=sum(r["pass_count"] - 1 for r in sub),
            fresh_finish_any=sum(any(r[f"time_{i}"] is not None for i in ROUNDS[1:]) for r in sub),
            ceiling=sum(r["any_finish"] for r in sub),
            missed=sum(r["missed_opportunity"] for r in sub),
        )
    rejected = [r for r in data if r["lag_screen_rejection"]]
    recovered = [r for r in data if r["first_time_under_retries"]]
    selection = paired((finished(primary[k]), finished(disabled[k])) for k in keys)
    require(selection["second_only"] == 0 and selection["first_only"] == len(recovered), "restart pairing")
    profile = Counter(r["rounds_finished"] for r in data)
    return dict(
        n=len(keys),
        policy=performance(policy, prior),
        comparator=performance(other, prior),
        unguarded_minimum_reserve=min(
            (budget.reserve(disabled[k]) for k in keys if not finished(disabled[k])), default=None
        ),
        paired=selection,
        streams=streams,
        stages=groups,
        finish_frequency={str(i): profile[i] for i in range(5)},
        ceiling=sum(r["any_finish"] for r in data),
        missed=sum(r["missed_opportunity"] for r in data),
        lag=dict(
            denied=len(rejected),
            rescued=sum(r["first_time_under_retries"] for r in rejected),
            possible=sum(r["any_finish"] for r in rejected),
        ),
        distinct_rescued_prefixes=len(
            {(k[0], start[k]["prefix_sha256"]) for k in keys if not finished(start[k]) and finished(primary[k])}
        ),
        distinct_rescued_pairs=len({k[:3] for k in keys if not finished(start[k]) and finished(primary[k])}),
        by_direction={
            a: paired((finished(primary[k]), finished(start[k])) for k in keys if k[3] == a) for a in archive.RECEIVERS
        },
    )


def calculate():
    bank, disabled, stage, prior, evidence, acquisition = load()
    main, off, tracks, rows, logs = {}, {}, {}, [], []
    for t in TRACKS:
        keys = sorted([k for k in bank[0] if k[0] == t], key=budget.visit_order)
        g = main[t] = operate(keys, bank, disabled)
        n = off[t] = operate(keys, bank, disabled, unguarded=True)
        sub = assigned(keys, bank, g, prior, stage)
        tracks[t] = record_summary(sub, keys, bank, disabled, g, n, prior)
        checks = tracks[t]["sensitivity"] = sensitivity(keys, bank, disabled)
        require(
            n["budget"] == g["budget"] and n["unused"] < tracks[t]["unguarded_minimum_reserve"], "unguarded batch slack"
        )
        require(checks["pass_only"]["unguarded"]["calls"] == len(keys), "incorrect planning-only budget")
        rows.extend(sub)
        for name, p in [("guarded", g), ("unguarded", n)]:
            logs.extend(dict(rule=name, **entry) for entry in p["decisions"])
    total = record_summary(
        rows, list(bank[0]), bank, disabled, join_allocations(main.values()), join_allocations(off.values()), prior
    )
    del total["unguarded_minimum_reserve"]  # Budget is per layout.
    orders = tracks[TRACKS[0]]["sensitivity"]["stream_orders"]
    total["sensitivity"] = dict(
        independent_visit_extremes={
            edge: sum(tr["sensitivity"]["visit_range"]["finishes"][edge] for tr in tracks.values())
            for edge in ("low", "high")
        },
        same_stream_order={
            order: sum(tr["sensitivity"]["stream_orders"][order]["finishes"] for tr in tracks.values())
            for order in orders
        },
        pass_only_finishes=sum(tr["sensitivity"]["pass_only"]["guarded"]["finishes"] for tr in tracks.values()),
        pass_only_budget=sum(tr["sensitivity"]["pass_only"]["budget"] for tr in tracks.values()),
    )
    require(sum(r["policy_steps"] for r in rows) == total["policy"]["spent"], "case costs")
    require(total["policy"]["budget"] == total["comparator"]["budget"] == 3213760224, "total budgets")
    require(
        total["streams"]["0"]["charged"] == 683173484 and total["comparator"]["spent"] == 3180627217, "initial costs"
    )
    require(total["lag"]["denied"] == 158, "historical screen")
    return dict(overall=total, tracks=tracks, sha256=evidence, acquisition=acquisition), rows, logs
