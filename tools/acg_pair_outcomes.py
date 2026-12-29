"""Audit both interpretations of the same four-cell reciprocal replay design.

All reads are from reduced records. No external libraries or simulator needed.
"""

import argparse
import json
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

if __package__:
    from .acg_playback_transitions import DIGESTS, RECEIVERS, SOURCE, TRACK_PAIRS, require
else:
    from acg_playback_transitions import DIGESTS, RECEIVERS, SOURCE, TRACK_PAIRS, require

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/research/acg-followup/transitions/pairs.json"
DOC = ROOT / "docs/research/acg-followup/transitions/pairs.md"
DURATIONS = (1000, 3000, 8000)


def histogram(values, low, high):
    freq = Counter(values)
    require(all(low <= x <= high for x in freq), "out-of-range effect")
    return {str(i): freq[i] for i in range(low, high + 1)}


def paired(tuples):
    counts = Counter(tuples)
    return {
        "both": counts[1, 1],
        "first_only": counts[1, 0],
        "second_only": counts[0, 1],
        "neither": counts[0, 0],
    }


def describe(quads):
    """The order is AA, BB, AB, BA. The first index is always the receiving prefix."""
    require(bool(quads), "empty set of comparisons")
    require(all(len(q) == 4 and all(i in (0, 1) for i in q) for q in quads), "expected binary 2 x 2")
    full = Counter("".join(map(str, q)) for q in quads)
    hist = histogram([a + b - c - d for a, b, c, d in quads], -2, 2)
    by_receiver = paired(v for a, b, c, d in quads for v in [(a, c), (b, d)])
    by_window = paired(v for a, b, c, d in quads for v in [(a, d), (b, c)])
    rows = sum(a + b - c - d for a, b, c, d in quads)
    for margins in (by_receiver, by_window):
        require(sum(margins.values()) == 2 * len(quads), "missing directed outcomes")
        require(margins["first_only"] - margins["second_only"] == rows, "inconsistent margins")
    return {
        "pairs": len(quads),
        "first_finishes": sum(a + b for a, b, _, _ in quads),
        "second_finishes": sum(c + d for _, _, c, d in quads),
        "difference_pp": 100 * rows / (2 * len(quads)),
        "same_receiver": by_receiver,
        "same_window": by_window,
        "count_difference": hist,
        "pairs_first_better": hist["1"] + hist["2"],
        "pairs_second_better": hist["-1"] + hist["-2"],
        "patterns": {"".join(k): full["".join(k)] for k in product("01", repeat=4)},
    }


def load():
    import hashlib

    path = SOURCE / "release.json"
    require(hashlib.sha256(path.read_bytes()).hexdigest() == DIGESTS[path.name], "historical ledger changed")
    cases, prefixes, windows, streams = defaultdict(dict), {}, {}, {}
    for r in json.loads(path.read_text())["rows"]:
        h = r["h"]
        if r["control"] or h == 0:
            continue
        pair = r["track"], r["seed"], r["worker"]
        cell = r["receiver"], r["mode"]
        key = (pair, h)
        require(h in DURATIONS and cell not in cases[key], "duplicate or unplanned cell")
        receiver = RECEIVERS.index(r["receiver"])
        other = int(r["mode"] == "exchange")
        require(r["mode"] in ("own", "exchange"), "invalid mode")
        require(prefixes.setdefault((pair, receiver), r["prefix_sha256"]) == r["prefix_sha256"], "prefix changed")
        window = windows.setdefault((pair, h, receiver ^ other), r["lock_sha256"])
        require(window == r["lock_sha256"], "mismatch in assigned tape")
        require(streams.setdefault(pair, (r["stream"], r["b"])) == (r["stream"], r["b"]), "seed or cut changed")
        success = r["terminal"] == "finish"
        require(success == (r["finish_ms"] is not None) == (r["verified"] is True), "unverified outcome")
        cases[key][cell] = int(success)
    require(Counter(p[0] for p in streams) == TRACK_PAIRS, "wrong cohort")
    require(len(cases) == len(streams) * len(DURATIONS), "missing duration")
    require(len(prefixes) == 244 and len(windows) == 732, "missing assigned inputs")
    cells = [(a, m) for m in ("own", "exchange") for a in RECEIVERS]
    require(all(set(r) == set(cells) for r in cases.values()), "incomplete reciprocal experiment")
    return {
        p: {
            h: (
                tuple(cases[p, h][cell] for cell in cells),
                windows[p, h, 0] == windows[p, h, 1],
            )
            for h in DURATIONS
        }
        for p in sorted(streams)
    }


def group(data):
    out, effect = {}, {}
    for h in DURATIONS:
        quads = [p[h][0] for p in data]
        effect[h] = [a + b - c - d for a, b, c, d in quads]
        identical = [q for p in data for q, match in [p[h]] if match]
        require(all(a == c and b == d for a, b, c, d in identical), "identical inputs changed completion")
        out[str(h)] = describe(quads) | {"equal_windows": len(identical)}
    diffs = [x - y for x, y in zip(effect[8000], effect[3000], strict=True)]
    out["change_3_to_8"] = {
        "pair_count_change": histogram(diffs, -4, 4),
        "widened": sum(v > 0 for v in diffs),
        "tied": diffs.count(0),
        "narrowed": sum(v < 0 for v in diffs),
        "change_pp": 100 * sum(diffs) / (2 * len(diffs)),
    }
    return out


def summary():
    data = load()
    return {
        "release_sha256": DIGESTS["release.json"],
        "bit_order": ["Standard own", "Once own", "Standard borrowed", "Once borrowed"],
        "overall": group(list(data.values())),
        "by_track": {t: group([v for k, v in data.items() if k[0] == t]) for t in TRACK_PAIRS},
    }


def line(label, margins):
    return (
        f"| {label} | " + " | ".join(str(margins[k]) for k in ("both", "first_only", "second_only", "neither")) + " |"
    )


def report(stats):
    cells = stats["overall"]
    rows = []
    by_duration = []
    for h in DURATIONS:
        result = cells[str(h)]
        for field, kind in [("same_receiver", "receiver"), ("same_window", "window")]:
            rows.append(line(f"{h // 1000} s, fixed {kind}", result[field]))
        values = " | ".join(map(str, result["count_difference"].values()))
        by_duration.append(f"| {h // 1000} s | {values} | {result['difference_pp']:+.1f} |")
    diff = cells["change_3_to_8"]
    return f"""# Pair-level differences under reciprocal playback

This exploratory analysis uses all 122 previously selected pairs and their three sets of planned windows.
No simulation was added. The [reduced counts](../../../../results/research/acg-followup/transitions/pairs.json)
give all 16 patterns by layout, including unobserved patterns.

For a given duration let Yij indicate a finish from prefix i with window j followed by the same replanning
rule. The two prefixes are A (Standard) and B (Once). The contrast for a pair in finish counts is

    C = (YAA + YBB) − (YAB + YBA).

In the rate gap each pair contributes C/2, with equal weight across pairs. Grouping by receiver gives
(YAA − YAB) + (YBB − YBA). Grouping by window gives (YAA − YBA) + (YBB − YAB). Each prefix and
each assigned window occurs on both sides. Terms additive in prefix and window cancel on the binary
outcome scale. This algebra describes the design. It supplies neither a causal physical mechanism nor
a test of independent, representative pairs. On early exits only the planned window is balanced.

| Duration | C = −2 | −1 | 0 | +1 | +2 | Mean gap in percentage points |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(by_duration)}

The gap widened within {diff["widened"]} pairs, tied in {diff["tied"]}, and narrowed in {diff["narrowed"]}
between three and eight seconds. The average change was {diff["change_pp"]:.2f} percentage points.
At eight seconds each of the two borrowed-only finishes shares its pair with an own-only finish in
the opposite direction. A pair-level tie can hide such disagreement.

| Duration and fixed quantity | Both finish | Own only | Borrowed only | Neither |
|---|---:|---:|---:|---:|
{chr(10).join(rows)}

Each row counts the same 244 comparisons regrouped in one of two ways. With a fixed receiver we switch
the assigned window. With a fixed window we switch the receiving prefix. At one second,
{cells["1000"]["equal_windows"]} pairs have identical tapes in the window. They are deterministic checks
in the first comparison. No pair has identical windows at three or eight seconds. These data include six
eight-second borrowed attempts that stopped before the planned return to search.
"""


def verify(write=False):
    calculated = summary()
    results = {OUT: json.dumps(calculated, sort_keys=True, indent=2) + "\n", DOC: report(calculated)}
    for path, content in results.items():
        if write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        require(path.read_text() == content, f"stale pair report {path.name}")
    return calculated


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    print(verify(parser.parse_args().write)["overall"]["change_3_to_8"])
