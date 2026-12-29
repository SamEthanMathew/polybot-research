"""Finite-batch lookup. Never use the actual cost of an untried attempt for admission."""

from __future__ import annotations


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def reserve(r, direct=True):
    start = r["b"] + 8000
    end = r["base_ms"] + 300
    ensure(r["h"] == 8000 and r["mode"] == "exchange" and start < end, "wrong condition")
    reserve = sum(min(1000, end - a) + 129 * min(4000, end - a) for a in range(start, end, 1000))
    return r["base_ms"] + start + reserve + ((r["base_ms"] + 3 * end) if direct else 0)


def charge(r, direct=True):
    finished = r["terminal"] == "finish"
    ensure(finished == (r["finish_ms"] is not None) == (r["verified"] is True), "unverified finish")
    due = r["ticks"] + ((r["base_ms"] + 3 * r["finish_ms"]) if finished and direct else 0)
    ensure(0 < due <= reserve(r, direct), "cost outside reserve")
    return due


def visit_order(key):
    track, seed, worker, receiver = key
    return track, seed, worker, ("standard", "once").index(receiver)


def allocation(first, fetch, *, order=None, rounds=(1, 2, 3), direct=True):
    """Evaluate one layout. fetch(key, index) is invoked only after reserving a complete call."""
    if order is None:
        order = sorted(first, key=visit_order)
    ensure(len(order) > 0 and len(order) == len(first) and set(order) == set(first), "order changed cohort")
    ensure(len({k[0] for k in order}) == 1, "each budget belongs to a single track")
    ensure(len(rounds) == len(set(rounds)) and set(rounds) <= {1, 2, 3}, "invalid round order")
    amounts = {k: reserve(first[k], direct) for k in order}
    budget = left = sum(amounts.values())
    attempts = {k: [] for k in order}
    closed = set()
    decisions = []
    for wave, index in enumerate((0, *rounds)):
        for k in order:
            if k in closed:
                continue
            before = left
            bound = amounts[k]
            enter = before >= bound
            terminal = None
            due = 0
            if enter:
                r = first[k] if index == 0 else fetch(k, index)
                ensure(bound == reserve(r, direct), "assigned budget changed")
                ensure(tuple(r[v] for v in ("track", "seed", "worker", "receiver")) == k, "trial identity")
                due = charge(r, direct)
                left -= due
                terminal = r["terminal"]
                attempts[k].append((index, r))
                if terminal in ("deadline", "finish"):
                    closed.add(k)
            decisions.append(
                dict(
                    track=k[0],
                    seed=k[1],
                    worker=k[2],
                    receiver=k[3],
                    wave=wave,
                    index=index,
                    before=before,
                    reserve=bound,
                    admitted=int(enter),
                    terminal=terminal,
                    cost=due,
                    after=left,
                )
            )
    ensure(all(x and x[0][0] == 0 for x in attempts.values()), "not all initial assignments served")
    ensure(left >= 0 and budget - left == sum(e["cost"] for e in decisions), "resource conservation")
    return dict(budget=budget, unused=left, attempts=attempts, decisions=decisions)
