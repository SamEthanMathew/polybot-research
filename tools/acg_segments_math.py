"""Exhaustive joint assignments for two openings and four binary segments."""

from itertools import combinations, product


_SLOTS = "1234"
_WINDOWS = tuple("".join(w) for w in product("AB", repeat=4))
_MASKS = tuple(sorted(
    "".join(shared) for k in range(5) for shared in combinations(_SLOTS, k)
))


def _validate(rows, faster):
    if faster not in ("A", "B"):
        raise ValueError("faster must be A or B")
    if not isinstance(rows, dict) or rows.keys() != {"A", "B"}:
        raise ValueError("expected openings A and B")
    for opening, cells in rows.items():
        if not isinstance(cells, dict) or cells.keys() != set(_WINDOWS):
            raise ValueError(f"{opening} must have all 16 absolute windows")
        for w, bit in cells.items():
            if type(bit) is not int or bit not in (0, 1):
                raise ValueError(f"{opening}/{w} must be integer 0 or 1")


def analyse(rows, faster):
    """Score every agreement mask and describe disagreements needed for two finishes.

    A mask requires agreement at its listed positions. Extra agreement is legal.
    A witness always lists A's window first. The minimal disagreement masks use
    inclusion order, so they can have different lengths. A shared successful
    window gives minimal=[""], while no successful pair gives minimal=[].
    """
    _validate(rows, faster)
    outcomes = []
    successful = set()
    for a, b in product(_WINDOWS, repeat=2):
        changed = frozenset(i for i, x, y in zip(_SLOTS, a, b) if x != y)
        score = rows["A"][a] + rows["B"][b]
        outcomes.append(((a, b), changed, score))
        if score == 2:
            successful.add(changed)

    masks = {}
    for shared in _MASKS:
        legal = {j: n for j, changed, n in outcomes if changed.isdisjoint(shared)}
        best = max(legal.values())
        fast = sum(
            rows[opening]["".join(faster if i in shared else opening for i in _SLOTS)]
            for opening in ("A", "B")
        )
        masks[shared] = {
            "best": best,
            "two": sum(n == 2 for n in legal.values()),
            "zero": sum(n == 0 for n in legal.values()),
            "choices": len(legal),
            "fast": fast,
            "fast_both": int(fast == 2),
            "witness": min(j for j, n in legal.items() if n == best),
        }

    mandatory = None
    if successful:
        mandatory = "".join(i for i in _SLOTS if all(i in s for s in successful))
    return {
        "masks": masks,
        "distance": min(map(len, successful), default=None),
        "mandatory": mandatory,
        "minimal": sorted(
            "".join(sorted(s))
            for s in successful
            if not any(t < s for t in successful)
        ),
    }
