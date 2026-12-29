"""Independent sharing bounds from completed public records, without a simulator.

verify("old") or verify("new") returns pairs, tracks and totals. Pair keys are
(track, seed, worker) or (track, replicate). All three levels use the same fields:

* none, first, last, both count the maximum number of finishes. first_conflicts,
  last_conflicts and both_conflicts count pairs losing a finish relative to none.
  own counts raw OO finishes.
* own_first_min and own_first_max sum the pairwise extremes when the first
  block must be the receiver's own, with a single common last block per pair.
* fast_first and fast_last have finishes, steps (recorded ticks), replay (T+3F
  standardized direct checks), better, tied, slower, failed and gain_ms. Compare
  each successful time with the receiver's saved time. gain_ms sums positive
  differences only. An unsuccessful search is a failure, never a tie.
* intact[(h_ms, guide)] has none, both, conflicts, own and exchange. The old
  panel has source only. New adds standard, once and any (hindsight union).

Pairs are equally weighted, with two receivers per pair. The policy selects the
faster saved lap before inspecting the recovery outcomes. The ceilings use all
outcomes and make no provision for the cost of discovering a successful choice.
"""

import argparse
import hashlib
import json
from collections import Counter
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "results/research"
ARMS = ("standard", "once")
COUNTS = {
    "old": {"desert-1": 30, "summer-5": 38, "summer-7": 24, "winter-3": 23, "winter-5": 7},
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
}
ARCHIVES = {
    "acg-extension/development": "13e862f7c9b5b8a5f2f1b0fbd8b00f40f5c18748fcb90c22f6f8ee356f9361ce",
    "acg-exchange/release": "55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e",
    "acg-followup/placement/switches/results": "767cb88a0bf00721152ad61a6f36d04679390e700ebfc9e8f1bdd5fa643202ba",
    "acg-followup/layouts/generation/results": "03b3bd1039aa8607d1770c0d90fbf3c7099c2c5f7872dd0e3a2b300fcb9fd548",
    "acg-followup/layouts/blocks/results": "4b7e038b280a99e2b3bcb5705d9ad0bd7a2f657515fd7459aa0c88648162e84b",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(name):
    raw = (ROOT / (name + ".json")).read_bytes()
    if name in ARCHIVES:
        require(hashlib.sha256(raw).hexdigest() == ARCHIVES[name], f"changed ledger {name}")
    return json.loads(raw)


def phase(name, labels, count):
    ledger = load(f"acg-followup/{name}/results")
    require(ledger["completed"] is True and ledger["study"] == name, f"incomplete {name}")
    rows = []
    for e in ledger["jobs"]:
        row = e["row"]
        require(e["status"] == "completed" and e["job"] == [row[k] for k in labels], f"bad job {name}")
        if row["finish_ms"] is not None:
            require(e["verification"]["fresh_process_verified"] is True, f"unchecked finish {name}")
        rows.append(row)
    require(len(rows) == count, f"wrong job count {name}")
    return rows, ledger["parameters"]


def won(row):
    finish = row["finish_ms"]
    success = finish is not None
    require(row["verified"] is (True if success else None), "inconsistent verification")
    require(success == (row["input_sha256"] is not None), "finish digest")
    if "terminal" in row:
        require(success == (row["terminal"] == "finish"), "terminal label")
    if success:
        require(0 < finish <= row["base_ms"] + 300, "outside finish limit")
    return int(success)


def unique(rows, key):
    result = {key(r): r for r in rows}
    require(len(result) == len(rows), "duplicate cell")
    return result


def read_panel(panel):
    """Use generation to select the pairs, then require their entire Cartesian product of attempts."""
    new = panel == "new"
    labels = ("track", "replicate") if new else ("track", "seed", "worker")
    arm = "arm" if new else "scheme"
    receiver = (*labels, "receiver")
    if new:
        generated, _ = phase("layouts/generation", (*labels, arm), 144)
        mixed, mp = phase("layouts/blocks", (*receiver, "order"), 216)
        trials, rp = phase("layouts/recovery", (*receiver, "mode", "h", "guide"), 1296)
        for k in ("generation_sha256", "qualification_sha256", "prediction_sha256"):
            require(mp[k] == rp[k], f"generation or handoff link {k}")
        require(mp["generation_sha256"] == ARCHIVES["acg-followup/layouts/generation/results"], "changed laps")
        durations, guides = (3000, 8000), ("source", *ARMS)
    else:
        generated = [r for r in load("acg-extension/development")["rows"] if r["scheme"] in ARMS]
        mixed, mp = phase("placement/switches", (*receiver, "order"), 488)
        require(mp["original_sha256"] == ARCHIVES["acg-exchange/release"], "changed original searches")
        trials = [r for r in load("acg-exchange/release")["rows"] if not r["control"] and r["h"]]
        durations, guides = (1000, 3000, 8000), ("source",)

    def pair(r):
        return tuple(r[k] for k in labels)

    laps = unique(generated, lambda r: (pair(r), r[arm]))
    all_pairs = {p for p, _ in laps}
    require(laps.keys() == set(product(all_pairs, ARMS)), "missing generated lap")
    eligible = {p for p in all_pairs if sum(won(laps[p, a]) for a in ARMS) == 2}
    require(Counter(p[0] for p in eligible) == COUNTS[panel], "wrong cohort")
    locked = unique(trials, lambda r: (pair(r), r["receiver"], r["h"], r.get("guide", "source"), r["mode"]))
    switches = unique(mixed, lambda r: (pair(r), r["receiver"], r["order"]))
    require(locked.keys() == set(product(eligible, ARMS, durations, guides, ("own", "exchange"))), "intact grid")
    require(switches.keys() == set(product(eligible, ARMS, ("OB", "BO"))), "mixed grid")
    return sorted(eligible), laps, locked, switches, durations, guides


def outcome_check(row, lap, refs, prefix, stream):
    """Count every assignment even if less than the scheduled window was played."""
    require(row["base_ms"] == lap["base_ms"] and row["b"] == lap["first_split"] + 1000, "starting time or cut")
    require(row["prefix_sha256"] == prefix and row["stream"] == stream, "changed receiver or proposal stream")
    require(row.get("reference_ticks", row["base_ms"]) == refs, "trace work")
    frame = row["handoff"]["frame"] if "handoff" in row else row["prefix_ticks"]
    require(row["b"] <= frame <= row["b"] + row["h"], "playback frame")
    require(row["ticks"] == refs + frame + sum(d["steps"] for d in row["path"]), "recorded steps")
    won(row)


def optimum(success, mask):
    """Enumerate the two choices jointly and compare with projected intersection."""
    left, right = success
    projected = [{k & mask for k, hit in enumerate(row) if hit} for row in success]
    collision = int(all(projected) and projected[0].isdisjoint(projected[1]))
    best = max(left[i] + right[j] for i, j in product(range(len(left)), repeat=2) if (i ^ j) & mask == 0)
    require(best == max(left) + max(right) - collision, "projected optimum")
    return best, collision


def intact_metrics(bits):
    """Columns are the absolute Standard and Once donors, irrespective of receiver."""
    free, _ = optimum(bits, 0)
    shared, conflict = optimum(bits, 1)
    own, exchange = bits[0][0] + bits[1][1], bits[0][1] + bits[1][0]
    require(conflict == int(abs(own - exchange) == 2), "binary contrast identity")
    return dict(none=free, both=shared, conflicts=conflict, own=own, exchange=exchange)


def policy(selected, saved):
    counts = dict.fromkeys(("finishes", "steps", "replay", "better", "tied", "slower", "failed", "gain_ms"), 0)
    for row, prior in zip(selected, saved, strict=True):
        counts["steps"] += row["ticks"]
        if not won(row):
            counts["failed"] += 1
            continue
        f = row["finish_ms"]
        counts["finishes"] += 1
        counts["replay"] += row["base_ms"] + 3 * f
        counts["better" if f < prior else "tied" if f == prior else "slower"] += 1
        counts["gain_ms"] += max(0, prior - f)
    return counts


def pair_metrics(p, laps, locked, switches, durations, guides):
    """Encode absolute blocks as two bits, high bit first. 00,01,10,11 stand for AA,AB,BA,BB."""
    saved = [laps[p, a]["finish_ms"] for a in ARMS]
    fast = int(saved[1] < saved[0])
    t = laps[p, "standard"]["base_ms"]
    refs = t + (sum(saved) if len(guides) == 3 else 0)
    stream = locked[p, "standard", 8000, "source", "own"]["stream"]
    prefixes = {a: switches[p, a, "OB"]["prefix_sha256"] for a in ARMS}
    require(len(set(prefixes.values())) == 2, "indistinguishable prefix inputs")
    intact, full = {}, []
    for h in durations:
        union = [[0, 0], [0, 0]]
        windows = {}
        for guide in guides:
            bits = [[0, 0], [0, 0]]
            for i, a in enumerate(ARMS):
                for j, donor in enumerate(ARMS):
                    row = locked[p, a, h, guide, "own" if i == j else "exchange"]
                    outcome_check(row, laps[p, a], refs, prefixes[a], stream)
                    require(row.get("donor", donor) == donor, "donor label")
                    require(windows.setdefault(j, row["lock_sha256"]) == row["lock_sha256"], "changed intact inputs")
                    bits[i][j] = won(row)
                    union[i][j] |= bits[i][j]
                if windows[0] == windows[1]:
                    require(bits[i][0] == bits[i][1], "identical windows have different outcomes")
            intact[h, guide] = intact_metrics(bits)
        if len(guides) == 3:
            intact[h, "any"] = intact_metrics(union)

    blocks, windows = {}, {}
    changes = switches[p, "standard", "OB"]["between_tape_changes"]
    for i, a in enumerate(ARMS):
        row = [None] * 4
        row[3 * i] = locked[p, a, 8000, "source", "own"]
        row[3 - 3 * i] = locked[p, a, 8000, "source", "exchange"]
        for order in ("OB", "BO"):
            x = switches[p, a, order]
            outcome_check(x, laps[p, a], refs, prefixes[a], stream)
            require(x["h"] == 8000 and x.get("guide", "source") == "source", "mixed window settings")
            require(x["between_tape_changes"] == changes, "inconsistent block changes")
            donors = [i if token == "O" else 1 - i for token in order]
            if "block_donors" in x:
                require(x["block_donors"] == [ARMS[d] for d in donors], "mixed donor names")
            for slot, donor in enumerate(donors):
                digest = x["block_sha256"][slot]
                require(blocks.setdefault((slot, donor), digest) == digest, "inconsistent absolute block")
            row[2 * donors[0] + donors[1]] = x
        for col, trial in enumerate(row):
            require(windows.setdefault(col, trial["lock_sha256"]) == trial["lock_sha256"], "changed donor sequence")
        full.append(row)
    for slot in (0, 1):
        require((blocks[slot, 0] == blocks[slot, 1]) == (changes[slot] == 0), "identical block status")
    for u, v in product(range(4), repeat=2):
        same = all(not (u ^ v) & (2 >> slot) or not changes[slot] for slot in (0, 1))
        require(same == (windows[u] == windows[v]), "inconsistent whole window equality")
        if same:
            require(all(won(r[u]) == won(r[v]) for r in full), "equivalent choices diverged")

    bits = [[won(r) for r in row] for row in full]
    result = dict(own=bits[0][0] + bits[1][3], intact=intact)
    for name, mask in (("none", 0), ("first", 2), ("last", 1), ("both", 3)):
        best, conflict = optimum(bits, mask)
        result[name] = best
        if mask:
            result[name + "_conflicts"] = conflict
    # Only AA/BA and AB/BB survive when the first block stays with its receiver.
    own_first = [bits[0][last] + bits[1][2 + last] for last in (0, 1)]
    result["own_first_min"], result["own_first_max"] = sorted(own_first)
    require(result["own_first_max"] <= result["last"], "restricted last exceeds ceiling")
    for name, cols in (("first", (2 * fast, 2 * fast + 1)), ("last", (fast, 2 + fast))):
        report = policy([full[i][col] for i, col in enumerate(cols)], saved)
        require(report["finishes"] <= result[name], "policy exceeds ceiling")
        result["fast_" + name] = report
    require(result["fast_last"]["finishes"] == own_first[fast], "shared last not from faster lap")
    require(result["own"] == intact[8000, "source"]["own"], "own count")
    return result


def total(rows):
    if isinstance(rows[0], int):
        return sum(rows)
    return {k: total([r[k] for r in rows]) for k in rows[0]}


def verify(panel="old"):
    if panel not in COUNTS:
        raise ValueError("expected 'old' or 'new'")
    keys, *data = read_panel(panel)
    pairs = {p: pair_metrics(p, *data) for p in keys}
    tracks = {name: total([r for p, r in pairs.items() if p[0] == name]) for name in COUNTS[panel]}
    totals = total(list(pairs.values()))
    require(total(list(tracks.values())) == totals, "track aggregation")
    return dict(pairs=pairs, tracks=tracks, totals=totals)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", choices=COUNTS, default="old")
    print(verify(parser.parse_args().panel)["totals"])
