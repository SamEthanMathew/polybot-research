"""Replay the two budget rules from closed public ledgers, without the policy or acquisition modules.

verify("new") checks the nine-layout panel. verify("old") checks the five-layout
panel separately. The returned mappings use receiver keys and zero-based stream
numbers. Charges include successful direct replays. Physics and freshness of
the proposal streams are separate checks.
"""

import argparse
import json
from collections import Counter
from functools import cache
from itertools import permutations, product
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1] / "results/research/acg-followup"
STUDIES = {"new": ("layouts/recovery", "layouts/retries"), "old": ("restarts/baseline", "restarts/fresh")}
RESERVE_TOTALS = {"new": 703_939_644, "old": 3_213_760_224}
RECEIVERS = ("standard", "once")
PAIRS = {
    "new": {
        "desert-2": 8,
        "desert-4": 7,
        "desert-5": 6,
        "summer-1": 3,
        "summer-2": 8,
        "summer-3": 7,
        "summer-6": 1,
        "winter-2": 8,
        "winter-4": 6,
    },
    "old": {"desert-1": 30, "summer-5": 38, "summer-7": 24, "winter-3": 23, "winter-5": 7},
}


def require(valid, message):
    if not valid:
        raise ValueError(message)


class Attempt(NamedTuple):
    steps: int
    replay: int
    finish_ms: int | None
    committed: bool
    playback_exit: bool

    @property
    def charge(self):
        return self.steps + self.replay


def reserve(base, cut, references):
    """Count overlapping lookahead by layer. Full playback and all commitments sum to L."""
    limit = base + 300
    remaining = limit - cut - 8000
    require(remaining > 0 and cut > 0 and cut % 1000 == 0, "invalid scheduled handoff")
    layers = sum(max(remaining - offset, 0) for offset in (0, 1000, 2000, 3000))
    return references + limit + 129 * layers + base + 3 * limit


def inspect(entry, new):
    """Use committed frames and winner indices as independent indicators of a move."""
    row = entry["row"]
    limit, start = row["base_ms"] + 300, row["b"] + 8000
    refs = row["reference_ticks"] if new else row["base_ms"]
    frame = row["handoff"]["frame"] if new else row["prefix_ticks"]
    end, path, stop, finish = (row[k] for k in ("end_frame", "path", "terminal", "finish_ms"))
    early = stop == "deadline"
    require(row["b"] <= frame <= start < limit and frame <= end <= limit, "attempt clock")
    require((not path) == early and (early or frame == start), "playback exit or handoff")
    if new:
        hand = row["handoff"]
        require(hand["early"] is early and hand["finished_during_playback"] is False, "unexpected playback")
        require(row["limit_ms"] == limit and row["guide_ms"] == row["base_ms"], "clock or source guide")
        require(row["base_ms"] + 2 * start < refs <= row["base_ms"] + 2 * limit, "three reference costs")
    if early:
        require(end == frame, "playback exit with commitment")
    elif stop == "no_candidate":
        require(path[-1]["a"] == end, "empty pool clock")
    else:
        require(stop in ("limit", "finish") and end == (limit if stop == "limit" else finish), "terminal clock")
        require(path[-1]["a"] < end <= path[-1]["a"] + 1000, "final commitment")
    ticks = refs + frame
    for i, decision in enumerate(path):
        at = start + 1000 * i
        move = min(1000, end - at)
        index = decision["index"]
        require(at == decision["a"] < limit and move >= 0, "decision clock")
        require(-1 <= index <= 128 and (index == -1) == (move == 0), "winner or commitment")
        require(129 <= decision["steps"] - move <= 129 * min(4000, limit - at), "candidate cost")
        ticks += decision["steps"]
    require(ticks == row["ticks"], "search steps")
    won = stop == "finish"
    require((finish is not None) == won and row["verified"] is (True if won else None), "unverified terminal")
    direct = entry["acquisition_verification_replay_ticks"]
    require(entry["acquisition_verifier_calls"] == int(won) and direct == (finish or 0), "acquisition check")
    fresh = entry["verification"]
    if won:
        require(fresh and fresh["fresh_process_verified"] is True and fresh["verifier_calls"] == 1, "fresh check")
        direct += fresh["verification_replay_ticks"]
        require(direct == row["base_ms"] + 3 * finish, "direct replay charge")
    else:
        require(fresh is None, "failure with success verification")
    require(ticks + direct <= reserve(row["base_ms"], row["b"], refs), "over reserve")
    return Attempt(ticks, direct, finish, end > frame, early)


def allocate(reserves, fetch, order, filtered):
    """Each layout has its own purse. fetch(key, stream) is called only after reservation."""
    require(sorted(order) == [1, 2, 3], "fresh stream permutation")
    queue = sorted(reserves, key=lambda key: (*key[:-1], RECEIVERS.index(key[-1])))
    balances = Counter()
    for key, amount in reserves.items():
        balances[key[0]] += amount
    budget = balances.total()
    routes = {key: () for key in queue}
    solved, stopped, rounds = {}, set(), []
    for stream in (0, *order):
        stats = dict(stream=stream, visits=0, passes=0, finishes=0, spent=0, replay=0)
        for key in queue:
            if key in stopped:
                continue
            stats["visits"] += 1
            track, amount = key[0], reserves[key]
            if balances[track] < amount:
                require(stream != 0, "unfunded initial attempt")
                continue
            balances[track] -= amount
            trial = fetch(key, stream)
            require(0 < trial.charge <= amount, "attempt outside reserve")
            balances[track] += amount - trial.charge
            routes[key] += (stream,)
            stats["passes"] += 1
            stats["spent"] += trial.charge
            stats["replay"] += trial.replay
            if trial.finish_ms is not None:
                stats["finishes"] += 1
                solved[key] = trial.finish_ms
                stopped.add(key)
            elif trial.playback_exit or (filtered and stream == 0 and not trial.committed):
                stopped.add(key)
        rounds.append(dict(**stats, unused=balances.total()))
    spent = sum(r["spent"] for r in rounds)
    require(spent + balances.total() == budget, "unbalanced ledger")
    return dict(
        routes=routes,
        finish_ms=solved,
        rounds=rounds,
        budget=budget,
        spent=spent,
        unused=balances.total(),
        passes=sum(map(len, routes.values())),
        finishes=len(solved),
        replay=sum(r["replay"] for r in rounds),
    )


def index(panel, first, fresh):
    """Join the selected initial and fresh attempts by assignment and stream, ignoring dispatch order."""
    new = panel == "new"
    labels = ("track", "replicate", "receiver") if new else ("track", "seed", "worker", "receiver")
    n = 2 * sum(PAIRS[panel].values())
    entries = {}
    for phase, data, count in zip(STUDIES[panel], (first, fresh), (n * (12 if new else 1), 3 * n), strict=True):
        require(data["study"] == phase and data["completed"] is True and len(data["jobs"]) == count, "incomplete phase")
        seen = set()
        for entry in data["jobs"]:
            job = tuple(entry["job"])
            require(entry["status"] == "completed" and job not in seen, "duplicate or incomplete job")
            seen.add(job)
            row = entry["row"]
            key = tuple(row[k] for k in labels)
            if new and data is first:
                require(job == (*key, row["mode"], row["h"], row["guide"]), "initial cell")
                if job[3:] != ("exchange", 8000, "source"):
                    continue
                stream = 0
            else:
                stream = row["round_no" if new else "round"]
                require(job == (*key, stream) and stream in ((0,) if data is first else (1, 2, 3)), "stream key")
            require(row["mode"] == "exchange" and row["h"] == 8000, "wrong handoff")
            require(row["guide"] == "source" if new else row["control"] is False, "wrong condition")
            entries[key, stream] = entry
    pairs = {key[:-1] for key, stream in entries if stream == 0}
    expected = {(*pair, arm) for pair, arm in product(pairs, RECEIVERS)}
    require(Counter(pair[0] for pair in pairs) == PAIRS[panel], "layout or receiver counts")
    require(entries.keys() == set(product(expected, range(4))), "incomplete four-stream panel")
    fixed = ("base_ms", "b", "prefix_sha256", "lock_sha256")
    fixed += ("reference_ticks", "handoff", "guide_sha256") if new else ("prefix_ticks", "playback_input_sha256")
    reserves = {}
    for key in sorted(expected):
        row = entries[key, 0]["row"]
        refs = row["reference_ticks"] if new else row["base_ms"]
        reserves[key] = reserve(row["base_ms"], row["b"], refs)
        for i in (1, 2, 3):
            retry = entries[key, i]["row"]
            require(all(retry[k] == row[k] for k in fixed), "changed handoff or cost basis")
    require(sum(reserves.values()) == RESERVE_TOTALS[panel], "panel reserve")
    return reserves, entries


def verify(panel="new"):
    """Check a complete panel. Report all attempts separately from the two schedules."""
    first, fresh = ((ROOT / study / "results.json") for study in STUDIES[panel])
    require(first.is_file() and fresh.is_file(), "both closed ledgers required")
    reserves, entries = index(panel, json.loads(first.read_bytes()), json.loads(fresh.read_bytes()))

    @cache
    def fetch(key, stream):
        return inspect(entries[key, stream], panel == "new")

    orders = {}
    for order in permutations((1, 2, 3)):
        orders["".join(map(str, order))] = {
            name: allocate(reserves, fetch, order, name == "filtered") for name in ("default", "filtered")
        }
    charges = {key: tuple(fetch(key, i).charge for i in range(4)) for key in reserves}
    all_runs = [fetch(*ix) for ix in entries]
    require(sum(r.playback_exit for r in all_runs) == 4 * (11 if panel == "new" else 6), "playback exit count")
    collection = dict(
        passes=len(entries),
        finishes=sum(r.finish_ms is not None for r in all_runs),
        steps=sum(r.steps for r in all_runs),
        replay=sum(r.replay for r in all_runs),
        spent=sum(map(sum, charges.values())),
    )
    require(collection["spent"] == collection["steps"] + collection["replay"], "collection accounting")
    return dict(reserves=reserves, charges=charges, orders=orders, collection=collection)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", choices=STUDIES, default="new")
    result = verify(parser.parse_args().panel)
    print("All attempts", result["collection"])
    for code, policies in result["orders"].items():
        for policy, report in policies.items():
            print(code, policy, {k: v for k, v in report.items() if isinstance(v, int)})
