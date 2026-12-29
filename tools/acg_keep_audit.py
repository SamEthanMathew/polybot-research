"""Independent check of the two four-block predictions from in-memory CSV rows."""

from itertools import product
from typing import NamedTuple

# The most significant bit is position 1. A is zero and B is one.
_WORDS = {"".join(word): i for i, word in enumerate(product("AB", repeat=4))}
_SHARED = {"12": 12, "13": 10, "14": 9, "23": 6, "24": 5, "34": 3}
_OLD = (0, 3, 12, 15)
_MENUS = {
    "intersection": (range(4), range(12, 16)),
    "keep1": (range(8), range(8, 16)),
    "keep2": (tuple(w for w in range(16) if not w & 4), tuple(w for w in range(16) if w & 4)),
    "original": (_OLD, _OLD),
    "all": (range(16), range(16)),
}


class _Cell(NamedTuple):
    hit: int
    charge: int
    played: int


def _trial(row, word):
    if row["terminal"] not in ("finish", "deadline", "no_candidate", "limit"):
        raise ValueError("unknown or incomplete trial")
    hit = int(row["finish_ms"] != "")
    if hit != (row["terminal"] == "finish") or int(row["original"]) != (word in _OLD):
        raise ValueError("wrong finish or coarse-window flag")
    played = int(row["played"])
    if not 0 <= played <= 8000 or (played < 8000 and row["terminal"] != "deadline"):
        raise ValueError("bad exposure")
    ticks, base = int(row["ticks"]), int(row["base_ms"])
    replay = 0
    if hit:
        finish = int(row["finish_ms"])
        if not 0 < finish <= base + 300:
            raise ValueError("finish outside time limit")
        replay = base + 3 * finish
    if ticks < 0 or int(row["replay"]) != replay or int(row["charged"]) != ticks + replay:
        raise ValueError("inconsistent direct replay or total charge")
    return _Cell(hit, ticks + replay, played)


def _index(pairs, cells):
    boards = {}
    for p in pairs:
        key = p["track"], int(p["replicate"])
        if key in boards or p["faster"] not in ("A", "B"):
            raise ValueError(f"duplicate pair or bad donor: {key}")
        if "saved_a_ms" in p and "saved_b_ms" in p:
            faster = "B" if int(p["saved_b_ms"]) < int(p["saved_a_ms"]) else "A"
            if faster != p["faster"]:
                raise ValueError(f"inconsistent faster lap: {key}")
        boards[key] = (p["faster"], {}, {})
    if not boards:
        raise ValueError("empty panel")
    for row in cells:
        key = row["track"], int(row["replicate"])
        if key not in boards or row["opening"] not in ("A", "B") or row["window"] not in _WORDS:
            raise ValueError(f"unknown pair, opening or window: {key}")
        arm = boards[key][1 if row["opening"] == "A" else 2]
        w = _WORDS[row["window"]]
        if w in arm:
            raise ValueError(f"repeated opening and window: {key}")
        arm[w] = _trial(row, w)
    if any(len(a) != 16 or len(b) != 16 for _, a, b in boards.values()):
        raise ValueError("incomplete set of windows")
    return boards.values()


def _empty():
    return dict(finishes=0, two=0, charged=0, cells=0, played=0, exits=0)


def _add(total, finishes, trials):
    total["finishes"] += finishes
    total["two"] += int(finishes == 2)
    for trial in trials:
        total["cells"] += 1
        total["charged"] += trial.charge
        total["played"] += trial.played
        total["exits"] += int(trial.played < 8000)


def verify(pairs, cells):
    """Aggregate complete labelled grids, joined by track and replicate.

    Positions count pairs with two finishes. Menus maximise the number of
    finishes sharing positions 3 and 4, charging each retained cell once.
    Matched compares the menus' two-finish indicators. Rules, receivers and
    differences describe the fixed-ending test, always Keep 1 minus Keep 2.
    Retrying a failed Fast cell adds one trial on just that opening.
    """
    positions = dict.fromkeys(_SHARED, 0)
    menus = {name: _empty() for name in _MENUS}
    matched = dict(wins=0, draws=0, losses=0)
    rules = {name: _empty() for name in ("keep1", "keep2", "fast", "retry1", "retry2")}
    receivers = dict(both=0, only1=0, only2=0, neither=0)
    differences = {str(i): 0 for i in range(-2, 3)}
    for donor, a, b in _index(pairs, cells):
        # Exhaustively compare words. A set bit in x XOR y marks disagreement.
        gaps = {x ^ y for x, y in product(a, b) if a[x].hit and b[y].hit}
        for label, mask in _SHARED.items():
            positions[label] += int(any(not gap & mask for gap in gaps))
        two = {}
        for name, (xs, ys) in _MENUS.items():
            best = max(a[x].hit + b[y].hit for x, y in product(xs, ys) if (x ^ y) & 3 == 0)
            _add(menus[name], best, [a[x] for x in xs] + [b[y] for y in ys])
            two[name] = int(best == 2)
        delta = two["keep1"] - two["keep2"]
        matched[("losses", "draws", "wins")[1 + delta]] += 1

        # The two high bits encode AB (4), BA (8), AA (0) or BB (12).
        f = 0 if donor == "A" else 3
        first, second = (a[4 + f], b[8 + f]), (a[8 + f], b[4 + f])
        fast = (a[f], b[12 + f])
        for left, right in zip(first, second, strict=True):
            receivers[("neither", "only2", "only1", "both")[2 * left.hit + right.hit]] += 1
        differences[str(sum(t.hit for t in first) - sum(t.hit for t in second))] += 1
        _add(rules["fast"], sum(t.hit for t in fast), fast)
        for i, moves in enumerate((first, second), 1):
            _add(rules[f"keep{i}"], sum(t.hit for t in moves), moves)
            retries = fast + tuple(t for t, prior in zip(moves, fast, strict=True) if not prior.hit)
            _add(rules[f"retry{i}"], sum(t.hit for t in retries), retries)
    return dict(
        pairs=len(pairs),
        positions=positions,
        menus=menus,
        matched=matched,
        rules=rules,
        receivers=receivers,
        differences=differences,
    )
