"""Closed-form check of the work needed to decide whether both openings can finish.

An order is chosen at every binary branch, including branches that go unvisited.
The three levels are OR over common suppliers, AND over openings, and OR over
free suppliers. The work of each attempted cell is fixed.
"""

from collections import Counter
from typing import NamedTuple

_COLUMNS = (((0, 1), (2, 3)), ((0, 2), (1, 3)))
_ORDERS = 128


class _Summary(NamedTuple):
    yes: int
    orders: int
    low: int
    high: int
    total: int
    main: int


def _combine(left, right, *, stop_on):
    """Combine independent child orders. The main order tries the left child first."""
    after_left = int(left.yes != stop_on)
    after_right = int(right.yes != stop_on)
    # A child is visited whenever ordered first, and also when its sibling
    # goes first and fails to settle the question. Count all sibling orders.
    return _Summary(
        yes=right.yes if after_left else left.yes,
        orders=2 * left.orders * right.orders,
        low=min(left.low + after_left * right.low, right.low + after_right * left.low),
        high=max(left.high + after_left * right.high, right.high + after_right * left.high),
        total=(1 + after_right) * right.orders * left.total + (1 + after_left) * left.orders * right.total,
        main=left.main + after_left * right.main,
    )


def _summarize(wins, costs, faster, shared):
    def supplier(common):
        def opening(row):
            def cell(free):
                col = 2 * common + free if shared == 0 else 2 * free + common
                work = costs[row][col]
                return _Summary(wins[row][col], 1, work, work, work, work)

            return _combine(cell(row), cell(1 - row), stop_on=1)

        return _combine(opening(1 - common), opening(common), stop_on=0)

    return _combine(supplier(faster), supplier(1 - faster), stop_on=1)


def _validate(wins, costs, faster, shared):
    for name, table in (("wins", wins), ("costs", costs)):
        if not isinstance(table, tuple) or len(table) != 2:
            raise ValueError(f"{name} must have two rows")
        if any(not isinstance(row, tuple) or len(row) != 4 for row in table):
            raise ValueError(f"{name} must have four columns")
    if any(type(x) is not int or x not in (0, 1) for row in wins for x in row):
        raise ValueError("wins must be binary integers")
    if any(type(x) is not int or x <= 0 for row in costs for x in row):
        raise ValueError("costs must be positive integers")
    if any(type(x) is not int or x not in (0, 1) for x in (faster, shared)):
        raise ValueError("faster and shared must be binary integers")


def audit(wins, costs, faster, shared):
    """Return feasibility and exact work for the 128 static orders on one pair.

    Both tables are tuples of two rows (A, B), each with columns AA, AB, BA, BB.
    Wins are 0 or 1 and costs are positive integer charges for visiting a cell.
    Use faster=0 for A (including ties), 1 for B. Use shared=0 for First, 1 for
    Last. The main order tries the faster supplier, recipient and own free block
    first at their respective levels. Each extremum is for its own metric.
    """
    _validate(wins, costs, faster, shared)
    steps = _summarize(wins, costs, faster, shared)
    trials = _summarize(wins, ((1, 1, 1, 1),) * 2, faster, shared)
    return dict(
        yes=steps.yes,
        cost_min=steps.low,
        cost_max=steps.high,
        cost_sum=steps.total,
        cost_main=steps.main,
        trials_min=trials.low,
        trials_max=trials.high,
        trials_sum=trials.total,
        trials_main=trials.main,
    )


def _merge(left, right, *, stop_on):
    """Convolve child histograms, retaining the multiplicity of skipped orders."""
    combined = Counter()
    for (answer, visited), (_, remaining) in ((left, right), (right, left)):
        if answer == stop_on:
            copies = remaining.total()
            for key, n in visited.items():
                combined[key] += n * copies
        else:
            for (a, i), n in visited.items():
                for (b, j), m in remaining.items():
                    combined[a + b, i + j] += n * m
    return (max if stop_on else min)(left[0], right[0]), combined


def histograms(wins, costs, faster, shared):
    """Count the 128 orders by step and trial totals, including negative answers.

    Faster changes the designated main order only. The distribution over all
    static orders is invariant to this choice.
    """
    _validate(wins, costs, faster, shared)
    suppliers = []
    for columns in _COLUMNS[shared]:
        openings = []
        for r in (0, 1):
            cells = [(wins[r][c], Counter({(costs[r][c], 1): 1})) for c in columns]
            openings.append(_merge(*cells, stop_on=1))
        suppliers.append(_merge(*openings, stop_on=0))
    _, joint = _merge(*suppliers, stop_on=1)
    steps, trials = Counter(), Counter()
    for (amount, count), n in joint.items():
        steps[amount] += n
        trials[count] += n
    return dict(cost=steps, trials=trials)


def _positive_costs(wins, costs, shared):
    """Charge each visited cell to the global orders that can reach it.

    Bit 0 picks the initial supplier. Bits 1 and 2 pick the initial opening
    within each supplier. Bits 3 to 6 pick the initial free supplier at each
    (supplier, opening). The bits always name identities, even on skipped paths.
    """
    groups = _COLUMNS[shared]
    works = [[any(wins[r][c] for c in cols) for r in (0, 1)] for cols in groups]
    feasible = [all(pair) for pair in works]
    if not any(feasible):
        return ()
    amounts = [0] * _ORDERS
    for s, cols in enumerate(groups):
        for r in (0, 1):
            for free, c in enumerate(cols):
                # Whenever the sibling alone would stop its parent, this
                # branch must precede that sibling for the leaf to be visited.
                mask = required = 0
                for prune, bit, preferred in (
                    (feasible[1 - s], 0, s),
                    (not works[s][1 - r], 1 + s, r),
                    (wins[r][cols[1 - free]], 3 + 2 * s + r, free),
                ):
                    if prune:
                        mask |= 1 << bit
                        required |= preferred << bit
                for order in range(_ORDERS):
                    if order & mask == required:
                        amounts[order] += costs[r][c]
    return amounts


def dominance(tables, by_speed=False):
    """Count global Last/First order pairs where Last reaches every YES count as cheaply.

    A cap is applied separately to each pair. Ranks count pairs, retaining
    tied charges. A missing kth YES costs infinity. Negative answers never
    contribute. With by_speed, a zero at any choice selects the faster
    saved lap, so a faster B requires reversing both rows and columns.
    """
    if type(by_speed) is not bool:
        raise ValueError("by_speed must be a boolean")
    profiles = [[[] for _ in range(_ORDERS)] for _ in (0, 1)]
    for wins, costs, faster in tables:
        _validate(wins, costs, faster, 0)
        if by_speed and faster:
            wins = tuple(row[::-1] for row in wins[::-1])
            costs = tuple(row[::-1] for row in costs[::-1])
        for shared, orders in enumerate(profiles):
            charges = _positive_costs(wins, costs, shared)
            if charges:
                for profile, amount in zip(orders, charges, strict=True):
                    profile.append(amount)
    first, last = (Counter(tuple(sorted(p)) for p in orders) for orders in profiles)
    return sum(
        n * m
        for a, n in first.items()
        for b, m in last.items()
        if len(b) >= len(a) and all(y <= x for x, y in zip(a, b, strict=False))
    )
