"""Independent, per-pair arithmetic for the four-stream PolyTrack check."""

from fractions import Fraction
from itertools import product
from math import prod

_OPENINGS = ("A", "B")
_WINDOWS = ("AA", "AB", "BA", "BB")
_SLOT = {"first": 0, "last": 1}
_LEGAL = {
    label: tuple((a, b) for a, b in product(_WINDOWS, repeat=2) if a[i] == b[i])
    for label, i in _SLOT.items()
}


def _validate(rounds, fast, probe):
    if fast not in _OPENINGS or probe not in _OPENINGS:
        raise ValueError("fast and probe must be ending donors A or B")
    if not isinstance(rounds, list) or len(rounds) != 4:
        raise ValueError("expected a list of four rounds in order")
    for r, board in enumerate(rounds):
        if not isinstance(board, dict) or board.keys() != set(_OPENINGS):
            raise ValueError(f"round {r} must have openings A and B")
        for opening, cells in board.items():
            if not isinstance(cells, dict) or cells.keys() != set(_WINDOWS):
                raise ValueError(f"round {r}, {opening} must have four absolute windows")
            for window, bit in cells.items():
                if type(bit) is not int or bit not in (0, 1):
                    raise ValueError(f"round {r}, {opening}/{window} must be integer 0 or 1")


def _ending(donor):
    return "A" + donor, "B" + donor


def _score_round(board, fast, probe):
    def count(a, b):
        return board["A"][a] + board["B"][b]

    row = {
        "free": sum(max(cells.values()) for cells in board.values()),
        "both": max(count(w, w) for w in _WINDOWS),
        "own": count("AA", "BB"),
        "late": count("AB", "BA"),
        "early": count("BA", "AB"),
        "borrowed": count("BB", "AA"),
        "fast": count(*_ending(fast)),
        "probe": count(*_ending(probe)),
        "uniform": Fraction(sum(sum(cells.values()) for cells in board.values()), 4),
    }
    row["coin"] = Fraction(row["own"] + row["late"], 2)
    for label, slot in _SLOT.items():
        counts = {j: count(*j) for j in _LEGAL[label]}
        # Each common supplier permits independent choices at the other slot.
        k = 0
        for donor in _OPENINGS:
            windows = [w for w in _WINDOWS if w[slot] == donor]
            k += prod(sum(cells[w] for w in windows) for cells in board.values())
        if k != sum(n == 2 for n in counts.values()):
            raise ValueError(f"{label} double-finish counts disagree")
        if Fraction(sum(counts.values()), 8) != row["uniform"]:
            raise ValueError(f"{label} does not sample each cell equally")
        row[label] = max(counts.values())
        row["n_" + label] = counts
        row["winners_" + label] = [j for j, n in counts.items() if n == row[label]]
        row["k_" + label] = k
        row["p_" + label] = Fraction(k, 8)
    delta = row["last"] - row["first"]
    row["direction"] = (delta > 0) - (delta < 0)
    row["fast_rescue"] = row["fast"] == 2 and row["first"] < 2
    return row


def _guarantee(rows, indices, side, choices, rival):
    """Intersect feasible sets across rounds, starting with the strongest claim."""
    counts = "n_" + side
    for margin in range(2, -3, -1):
        feasible = set(choices)
        for r in indices:
            target = rows[r][rival] + margin
            feasible.intersection_update(j for j, n in rows[r][counts].items() if n >= target)
        if feasible:
            j = min(feasible)
            r = next(r for r in indices if rows[r][counts][j] == rows[r][rival] + margin)
            return {
                "margin": margin,
                "assignment": j,
                "round": r,
                "reply": rows[r]["winners_" + rival][0],
                "ties": sorted(feasible),
            }
    raise ValueError("no assignment meets even the minimum margin")


def audit_rounds(rounds, fast, probe):
    """Score one pair using four A/B maps from absolute windows to integer bits.

    The full and fresh guarantees use rounds 0–3 and 1–3 respectively. The
    named side fixes its assignment. First faces adaptive Last, all others
    face adaptive First. Witness tuples list A's window before B's window.
    Per-round n_first and n_last map these tuples to finish counts. The k
    fields count assignments finishing both openings and the p fields give
    their probabilities under uniform choice. Winner transfer always starts
    from all round-0 optima with equal weights.
    """
    _validate(rounds, fast, probe)
    rows = [_score_round(board, fast, probe) for board in rounds]
    for label in _SLOT:
        winners = rows[0]["winners_" + label]
        for row in rows:
            mean = Fraction(sum(row["n_" + label][j] for j in winners), len(winners))
            row["transfer_" + label] = mean
            row["regret_" + label] = row[label] - mean

    def margins(indices):
        return {
            "last": _guarantee(rows, indices, "last", _LEGAL["last"], "first"),
            "first": _guarantee(rows, indices, "first", _LEGAL["first"], "last"),
            "fast": _guarantee(rows, indices, "last", [_ending(fast)], "first"),
            "probe": _guarantee(rows, indices, "last", [_ending(probe)], "first"),
        }

    cells = {
        opening: {w: sum(board[opening][w] for board in rounds) for w in _WINDOWS}
        for opening in _OPENINGS
    }
    return {
        "rounds": rows,
        "full": margins(range(4)),
        "fresh": margins(range(1, 4)),
        "cell_counts": cells,
        "changed_cells": sum(0 < n < 4 for counts in cells.values() for n in counts.values()),
        "changed_direction": len({row["direction"] for row in rows}) > 1,
    }
