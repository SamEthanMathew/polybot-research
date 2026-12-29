"""Public numerical audit of the four windows crossed with three guides.

preflight() uses only the four closed inputs (generation, qualification,
prediction and source blocks). verify(mixed_only=True) adds the two mixed
guides. verify() also requires completed intact recovery. No private worker
records, plans, game files, simulation or analysis code are used.

The full return value includes pairs[(track, replicate)], tracks[track],
totals and distinct (the 22 pairs with three different guides). Each maps
source, standard, once and any to integer metrics. n counts receivers.
OO, OB, BO and BB count finishes. none, first, last and both are ceilings.
Fields ending in _conflicts count pairs losing one finish. own_first_min and
own_first_max sum the extrema when the first block must be own. 'any' allows
each receiver/window to pick a guide with hindsight before applying sharing.
"""

import argparse
import hashlib
import json
import math
from bisect import bisect_left, bisect_right
from collections import Counter
from functools import cache
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "results/research/acg-followup/layouts"
ARMS = ("standard", "once")
GUIDES = ("source", *ARMS)
MIXED = ("OB", "BO")
ORDERS = ("OO", *MIXED, "BB")
MODES = {"OO": "own", "BB": "exchange"}
CAP = 20_000_000
PLAN = "b3cd2a9284df5fd9374f301a13210662983db4ffc0ca55cf22368919d4c6ba4a"
BLOCKS_SEAL = "c6a7110879ef639f162ac004408f4dbce86c283265ce9ca4731f5018836700ff"
INPUTS = {
    "generation": "03b3bd1039aa8607d1770c0d90fbf3c7099c2c5f7872dd0e3a2b300fcb9fd548",
    "qualification": "51fd1e8b46a8db4073129d7ea505a19841ef1afb6cef4cf58cc29745a771d475",
    "prediction": "fa0ae3f44f7034b7990a8c9b9d56767224409d2fe90e9791b834ffc1711fdd93",
    "blocks": "4b7e038b280a99e2b3bcb5705d9ad0bd7a2f657515fd7459aa0c88648162e84b",
}
COUNTS = {
    "generation": 144,
    "qualification": 72,
    "prediction": 432,
    "blocks": 216,
    "mixed-guides": 432,
    "recovery": 1296,
}
OUTPUT = ("path", "ticks", "terminal", "end_frame", "finish_ms", "verified", "input_sha256")
VARY = {
    *OUTPUT,
    "guide",
    "guide_ms",
    "guide_sha256",
    "guide_window_covers_final",
    "lock_matches_guide",
    "prefix_through_handoff_matches_guide",
    "cpu_us",
    "wall_ms",
}


def check(ok, key, reason):
    if not ok:
        raise ValueError(f"{key} — {reason}")


def digest(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def public(fields):
    obj = dict(fields)
    check(len(fields) == len(obj), "JSON", "duplicate field")
    check(
        not obj.keys() & {"recording", "keys", "tape", "trackData", "controls", "cutoff_recording"},
        "JSON",
        "unexpected private data",
    )
    return obj


def ledger(phase):
    raw = (ROOT / phase / "results.json").read_bytes()
    checksum = hashlib.sha256(raw).hexdigest()
    if phase in INPUTS:
        check(checksum == INPUTS[phase], phase, "changed source ledger")
    data = json.loads(raw, object_pairs_hook=public)
    check(data["completed"] is True and data["study"] == f"layouts/{phase}", phase, "unfinished or wrong ledger")
    rows = {tuple(e["job"]): e for e in data["jobs"]}
    check(len(rows) == len(data["jobs"]) == COUNTS[phase], phase, "missing or duplicate job")
    check(all(e["status"] == "completed" for e in rows.values()), phase, "incomplete job")
    check(digest(data["manifest_sha256"]), phase, "manifest digest")
    params = data["parameters"]
    if phase in ("recovery", "blocks", "mixed-guides"):
        for parent in ("generation", "qualification", "prediction"):
            check(params[parent + "_sha256"] == INPUTS[parent], phase, f"wrong {parent} ledger")
        check(params["cap"] == CAP, phase, "different step cap")
    return rows, params, checksum


@cache
def draws(seed, limit):
    """Reconstruct the sequence of absolute decision draw counters without proposal values."""
    used = 0
    modulus = 1 << 32

    def uniform():
        nonlocal used
        used += 1
        x = (seed + used * 0x6D2B79F5) % modulus
        x = ((x ^ (x >> 15)) * (x | 1)) % modulus
        x ^= (x + (x ^ (x >> 7)) * (x | 61)) % modulus
        return (x ^ (x >> 14)) / modulus

    mass = math.exp(-0.5)
    cdf = [mass]
    for i in range(1, 17):
        mass *= 0.5 / i
        cdf.append(cdf[-1] + mass)
    check(cdf[-1] > 1 - 1 / modulus, seed, "truncated Poisson CDF")
    totals = [0]
    for _ in range(0, limit, 1000):
        for _ in range(128):
            for _ in range(1 + bisect_left(cdf, uniform())):
                phase = 0.5 < uniform() <= 0.7
                used += 5 if phase else 4
        totals.append(used)
    check(used < 100_000, seed, "draw envelope")
    return totals


def inputs():
    generation, gp, _ = ledger("generation")
    qualification, _, _ = ledger("qualification")
    probes, _, _ = ledger("prediction")
    blocks, _, _ = ledger("blocks")
    labels = {(s["track"], s["replicate"]): s["recovery"] for s in gp["streams"]}
    pairs = {}
    for p, entry in qualification.items():
        q = entry["qualification"]
        arms = {a: generation[*p, a] for a in ARMS}
        both = all(v["row"]["verified"] is True for v in arms.values())
        check(q["eligible"] is both, p, "generation vs eligibility")
        if not both:
            continue
        t, b = q["base_ms"], q["b"]
        source = arms["standard"]
        lengths = {"source": t}
        hashes = {"source": source["row"]["source_sha256"]}
        crossings = {"source": source["verification"]["reference_crossings"]}
        for a, v in arms.items():
            row, proof = v["row"], v["verification"]
            check(proof["fresh_process_verified"] is True and not proof["strict_violations"], p, "unverified lap")
            check(row["source_sha256"] == hashes["source"] and row["base_ms"] == t, p, "source lap")
            check(proof["reference_crossings"] == crossings["source"], p, "crossing reference")
            check(row["first_split"] + 1000 == b and b + 8000 < row["finish_ms"] <= t + 300, p, "tape or cut")
            lengths[a], hashes[a], crossings[a] = row["finish_ms"], row["input_sha256"], proof["candidate_crossings"]
        unique = len(set(hashes.values()))
        check(unique == 3 or (unique == 2 and hashes["standard"] == hashes["source"]), p, "guide coincidence")
        if unique == 2:
            check(lengths["standard"] == t and crossings["standard"] == crossings["source"], p, "duplicate guide")
        anchors = {}
        for a, order in product(ARMS, ORDERS):
            if order in MIXED:
                anchors[a, order] = blocks[*p, a, order]["row"]
            else:
                probe = probes[*p, a, MODES[order], 8000]["row"]
                check(probe["guide_sha256"] == hashes, p, "probe guide identities")
                anchors[a, order] = probe
        pairs[p] = dict(
            q=q,
            anchors=anchors,
            lengths=lengths,
            hashes=hashes,
            crossings=crossings,
            stream=labels[p],
            distinct=unique == 3,
        )
    check(len(pairs) == 54 and sum(v["distinct"] for v in pairs.values()) == 22, "pairs", "eligibility or guides")
    return pairs, blocks


def observed_histories(pairs):
    """Identical played controls across replicates can use different streams and other guides.

    Compare the exposed pose, checkpoint and same-guide diagnostics across
    replicates. Record whole-car digest differences separately. Within a
    replicate handoff_check requires the entire recorded handoff to match.
    """
    handoffs, states, scores = {}, {}, {}
    for p, ctx in pairs.items():
        for row in ctx["anchors"].values():
            hand = row["handoff"]
            key = p[0], hand["frame"], hand["input_sha256"]
            exposed = {k: v for k, v in hand.items() if k != "state_sha256"}
            check(handoffs.setdefault(key, exposed) == exposed, p, "played controls changed exposed state")
            states.setdefault(key, set()).add(hand["state_sha256"])
            if row["choice"]:
                for g in GUIDES:
                    identity = key, ctx["hashes"][g], ctx["lengths"][g]
                    value = row["choice"]["scores"][g]
                    check(scores.setdefault(identity, value) == value, p, "repeated history and guide changed score")
    return dict(
        unique_played_histories=len(handoffs), varying_state_digest_groups=sum(len(s) > 1 for s in states.values())
    )


def check_schedule(blocks, added, params):
    fixed = dict(
        plan_sha256=PLAN,
        blocks_sha256=INPUTS["blocks"],
        blocks_manifest=BLOCKS_SEAL,
        orders=list(MIXED),
        guides=list(ARMS),
        trace_order=list(GUIDES),
        h=8000,
        block_ms=4000,
        reserve_with_checks=3_271_988_624,
    )
    for field, value in fixed.items():
        check(params[field] == value, "mixed-guides", f"changed {field}")
    check(1 <= params["max_workers"] <= 6, "mixed-guides", "worker ceiling")
    check(list(added) == [(*key, g) for key in blocks for g in ARMS], "mixed-guides", "dispatch order")


def exposure(key, row, ctx):
    """Re-derive scheduled and reached donor ticks. A hash cannot reveal unrecorded input bytes."""
    receiver, order = key[2:4]
    partner = ARMS[1 - ARMS.index(receiver)]
    donors = [receiver if letter == "O" else partner for letter in order]
    geom = ctx["q"]["geometry"]
    locks = geom["windows"]["8000"]
    halves = row["source_blocks_sha256"]
    check(row["donor"] == partner and row["block_donors"] == donors, key, "absolute donors")
    check(row["windows_sha256"] == {g: locks[g] for g in GUIDES}, key, "window hashes")
    check(halves == ctx["anchors"]["standard", "OB"]["source_blocks_sha256"], key, "block identity")
    check(row["block_sha256"] == [halves[g][j] for j, g in enumerate(donors)], key, "scheduled blocks")
    for g in GUIDES:
        check((row["block_sha256"] == halves[g]) == (row["lock_sha256"] == locks[g]), key, "window equality")
    changes = row["between_tape_changes"]
    check(len(changes) == 2 and sum(changes) == locks["differing_ticks"], key, "number of changed controls")
    check(0 <= changes[0] - geom["windows"]["3000"]["differing_ticks"] <= 1000, key, "first four seconds")
    for j, n in enumerate(changes):
        check(0 <= n <= 4000 and (n == 0) == (halves["standard"][j] == halves["once"][j]), key, "changed block")
    first = next(
        e["row"]["first_difference_ms"]
        for e in ctx["q"]["full"]
        if e["row"]["receiver"] == receiver and e["row"]["donor"] == partner
    )
    if first is not None:
        check((changes[0] > 0) == (first < 4000), key, "whole replay and first block disagree")
    hand = row["handoff"]
    elapsed = hand["frame"] - row["b"]
    played = [min(elapsed, 4000), max(0, elapsed - 4000)]
    borrowed = order.index("B")
    used, planned = played[borrowed], changes[borrowed]
    actual = row["actual_changed_ticks"]
    check(row["played_block_ticks"] == played and row["planned_borrowed_ticks"] == 4000, key, "exposure")
    check(row["actual_borrowed_ticks"] == used and row["planned_changed_ticks"] == planned, key, "borrowed ticks")
    check(0 <= actual <= used and 0 <= planned - actual <= 4000 - used, key, "changed ticks")
    if borrowed == 0 and first is not None:
        check((actual > 0) == (first < used), key, "first executed change")
    pure = row["pure_history_sha256"]
    check((hand["input_sha256"] == pure[receiver]) == (actual == 0), key, "changed input digest")
    for donor, intact in ((receiver, "OO"), (partner, "BB")):
        probe = ctx["anchors"][receiver, intact]
        if hand["frame"] == probe["handoff"]["frame"]:
            check(pure[donor] == probe["handoff"]["input_sha256"], key, "intact prefix at same frame")
        if pure[donor] == hand["input_sha256"]:
            check(hand == probe["handoff"] and row["choice"] == probe["choice"], key, "identical applied history")
        if elapsed == 8000:
            check((pure[donor] == hand["input_sha256"]) == (row["lock_sha256"] == locks[donor]), key, "full input")


def handoff_check(key, row, ctx):
    _, _, receiver, order, guide = key
    anchor = ctx["anchors"][receiver, order]
    q, geom = ctx["q"], ctx["q"]["geometry"]
    t, b = q["base_ms"], q["b"]
    stop, limit = b + 8000, t + 300
    labels = tuple(row[k] for k in ("track", "replicate", "receiver"))
    check(labels == key[:3] and row["guide"] == guide and row["h"] == 8000, key, "condition labels")
    check(row["base_ms"] == t and row["b"] == b and row["limit_ms"] == limit and row["cap"] == CAP, key, "limits")
    check(row["stream"] == ctx["stream"] and row["reference_ticks"] == sum(ctx["lengths"].values()), key, "setup")
    check(row["prefix_sha256"] == geom["cut"][receiver]["prefix_sha256"], key, "wrong prefix")
    check(row["guide_ms"] == ctx["lengths"][guide] and row["guide_sha256"] == ctx["hashes"][guide], key, "guide")
    check(row["guide_window_covers_final"] is (limit <= row["guide_ms"] + 4000), key, "alignment range")
    for field in ("handoff", "choice", "donor", "mode", "prefix_sha256", "lock_sha256"):
        check(row[field] == anchor[field], key, f"changed {field}")
    if order in MIXED:
        check(row.keys() == anchor.keys() and row["order"] == order and row["mode"] == "mixed", key, "mixed schema")
        for field in anchor.keys() - VARY:
            check(row[field] == anchor[field], key, f"changed {field}")
        exposure(key, row, ctx)
    else:
        donor = receiver if order == "OO" else ARMS[1 - ARMS.index(receiver)]
        check(row["mode"] == MODES[order] and row["donor"] == donor, key, "intact donor")
        check(row["lock_sha256"] == geom["windows"]["8000"][donor], key, "intact controls")
    hand = row["handoff"]
    frame, cp = hand["frame"], hand["checkpoint"]
    limits = [c + 2000 for c in ctx["crossings"]["source"]]
    check(row["checkpoint_limits"] == limits and b <= frame <= stop, key, "source clock or handoff")
    check(geom["cut"][receiver]["checkpoint"] <= cp <= len(limits), key, "checkpoint progress")
    early, finished = hand["early"], hand["finished_during_playback"]
    check(early is (not finished and cp < len(limits) and frame > limits[cp]), key, "playback guard")
    check(early is (row["terminal"] == "deadline") and (early or finished) == (not row["path"]), key, "exit")
    check((not early or frame == limits[cp] + 1) and (early or finished or frame == stop), key, "playback end")
    check((row["choice"] is None) == (not row["path"]), key, "diagnostic scores")
    if row["choice"] is not None:
        scores = row["choice"]["scores"]
        for name, s in scores.items():
            check(s["duration"] == ctx["lengths"][name] and s["lag"] == frame - s["matched_tick"], key, "guide time")
            check(bisect_right(ctx["crossings"][name], s["matched_tick"]) == s["checkpoint"], key, "guide progress")
            value = s["lag"] + 100 * s["distance_m"] + 20 * max(0, s["signed_deficit_mps"]) + 5 * s["heading_deg"]
            check(s["value"] == value and s["estimate"] == value + s["duration"], key, "score components")
        if not ctx["distinct"]:
            check(scores["source"] == scores["standard"], key, "same guide, different diagnostic")
    matches = row["lock_sha256"] == geom["windows"]["8000"][guide]
    prefix = geom["source_prefix_sha256"] if guide == "source" else geom["cut"][guide]["prefix_sha256"]
    full = matches and row["prefix_sha256"] == prefix
    check(row["lock_matches_guide"] is matches, key, "window match")
    check(row["prefix_through_handoff_matches_guide"] is (full if row["path"] else None), key, "prefix match")


def search_check(key, entry, ctx):
    row = entry["row"]
    t, b = row["base_ms"], row["b"]
    limit, stop = t + 300, b + 8000
    hand, path, end = row["handoff"], row["path"], row["end_frame"]
    frame, finish, terminal = hand["frame"], row["finish_ms"], row["terminal"]
    check(frame <= end <= limit and row["cpu_us"] > 0 and row["wall_ms"] >= 0, key, "time accounting")
    random = draws(row["stream"], limit)
    check(row["draws"] == random[stop // 1000], key, "skipped draws")
    ticks = row["reference_ticks"] + frame
    for i, d in enumerate(path):
        at = stop + i * 1000
        move = min(1000, end - at)
        check(d["a"] == at < limit and d["draws"] == random[at // 1000 + 1], key, "decision time or draws")
        check(move >= 0 and (move == 0) == (d["index"] == -1) and -1 <= d["index"] <= 128, key, "winner")
        check(129 <= d["steps"] - move <= 129 * min(4000, limit - at), key, "candidate cost")
        ticks += d["steps"]
    if not path:
        check(end == frame and (finish is not None) == hand["finished_during_playback"], key, "exit work")
        if finish is not None:
            check(row["input_sha256"] == hand["input_sha256"], key, "playback finish recording")
    elif terminal == "no_candidate":
        check(path[-1]["a"] == end, key, "empty pool")
    else:
        check(terminal == "finish" or (terminal == "limit" and end == limit), key, "terminal class")
        check(path[-1]["a"] < end <= path[-1]["a"] + 1000, key, "final commitment")
    success = terminal == "finish"
    check(row["verified"] is (True if success else None) and success == (finish is not None), key, "finish evidence")
    check(entry["acquisition_verifier_calls"] == int(success), key, "acquisition verifier")
    check(entry["acquisition_verification_replay_ticks"] == (finish or 0), key, "acquisition replay")
    v = entry["verification"]
    if success:
        check(finish == end and digest(row["input_sha256"]), key, "finish time or hash")
        check(v and v["fresh_process_verified"] is True and v["verifier_calls"] == 1, key, "fresh replay")
        check(v["verification_replay_ticks"] == t + 2 * finish, key, "fresh replay cost")
        actual, ref = v["candidate_crossings"], ctx["crossings"]["source"]
        check(v["reference_crossings"] == ref and len(actual) == len(ref), key, "required checkpoints")
        check(actual == sorted(actual) and all(type(f) is int and 0 < f <= finish for f in actual), key, "crossings")
        prior = ctx["crossings"][key[2]]
        check(actual[: bisect_right(actual, b)] == prior[: bisect_right(prior, b)], key, "prefix crossings")
        check(bisect_right(actual, frame) == hand["checkpoint"], key, "handoff checkpoint")
        late = [dict(checkpoint=i, frame=f, limit=ref[i] + 2000) for i, f in enumerate(actual) if f > ref[i] + 2000]
        check(v["strict_violations"] == late, key, "strict deadline record")
    else:
        check(v is None and row["input_sha256"] is None, key, "failed job with proof")
        late = []
    reserve = 7 * limit + stop + math.ceil((limit - stop) / 1000) * 517_000
    replay = t + 3 * finish if success else 0
    check(ticks == row["ticks"] and ticks + replay <= reserve <= CAP, key, "charged work")
    return Counter(
        jobs=1,
        finishes=int(success),
        steps=ticks,
        replay=replay,
        verifier_calls=2 * int(success),
        charged=ticks + replay,
        late_finishes=int(bool(late)),
        violations=len(late),
        reserve=reserve,
    )


def compare_output(left, right, key):
    """Compare exposed results, excluding process timing and separate terminal-extension records."""
    for field in (*OUTPUT, "handoff", "choice", "draws"):
        check(left["row"][field] == right["row"][field], key, f"equivalent search changed {field}")
    for entry in (left, right):
        check((entry["verification"] is not None) == (entry["row"]["finish_ms"] is not None), key, "proof status")
    if left["verification"]:
        for field in ("candidate_crossings", "reference_crossings", "strict_violations"):
            check(left["verification"][field] == right["verification"][field], key, "duplicate proof")


def consistency(p, ctx, cases, checks):
    """Match exact histories within a pair. Different streams across replicates are never pooled."""
    repeated, paired, driven, outputs = {}, {}, {}, {}
    for (receiver, order, guide), entry in cases.items():
        key = *p, receiver, order, guide
        row = entry["row"]
        hand = row["handoff"]
        # The same absolute donor window appears on both receivers, with different names.
        absolute = tuple(receiver if c == "O" else ARMS[1 - ARMS.index(receiver)] for c in order)
        check(paired.setdefault(absolute, row["lock_sha256"]) == row["lock_sha256"], key, "cross-receiver controls")
        history = receiver, hand["frame"], hand["input_sha256"]
        if not row["path"]:
            check(row["terminal"] in ("deadline", "finish"), key, "invalid playback exit")
            compare_output(cases[receiver, order, "source"], entry, key)
        if row["finish_ms"] is not None:
            v = entry["verification"]["candidate_crossings"]
            through = v[: bisect_right(v, hand["frame"])]
            check(driven.setdefault(history, through) == through, key, "same history changed crossings")
            result = row["finish_ms"], v
            check(outputs.setdefault(row["input_sha256"], result) == result, key, "same finish digest diverged")
        # The digest spans the complete guide, not just its prefix or the assigned window.
        identity = history, (row["guide_ms"], row["guide_sha256"])
        if identity in repeated:
            prior = repeated[identity]
            compare_output(prior, entry, key)
            checks["repeated_searches"] += 1
        else:
            repeated[identity] = entry
        if guide != "source" and ctx["hashes"][guide] == ctx["hashes"]["source"]:
            compare_output(cases[receiver, order, "source"], entry, key)
            checks["same_guide_mixed" if order in MIXED else "same_guide_intact"] += 1
    for receiver, order in product(ARMS, ORDERS):
        key = receiver, order, "source"
        if key not in cases:
            continue
        row = cases[key]["row"]
        checks["handoffs"] += 1
        checks["presearch_exits"] += int(not row["path"])
        # A mixed assignment can end before its first changed tick. In that
        # case the hypothetical pure prefix must reconstruct the very same stop.
        if order in MIXED:
            for pure in MODES:
                other = receiver, pure, "source"
                if other not in cases:
                    continue
                before = cases[other]["row"]
                assigned = before["lock_sha256"] == row["lock_sha256"]
                same = before["handoff"]["input_sha256"] == row["handoff"]["input_sha256"]
                check(not assigned or same, p, "identical scheduled controls diverged")
                check(
                    same == (row["pure_history_sha256"][before["donor"]] == row["handoff"]["input_sha256"]),
                    p,
                    "applied prefix match",
                )
                if same:
                    checks["mixed_intact_repeats"] += 1
                    for g in GUIDES:
                        compare_output(cases[receiver, order, g], cases[receiver, pure, g], p)


def ceilings(table):
    """Maximise over private donor choices for each possible common block, then test set intersection."""
    rows = []
    counts = dict.fromkeys(ORDERS, 0)
    for i in (0, 1):
        by_sequence = {}
        for order in ORDERS:
            v = table[ARMS[i], order]
            check(v in (0, 1), order, "non-binary outcome")
            counts[order] += v
            by_sequence[tuple(i if c == "O" else 1 - i for c in order)] = v
        rows.append(by_sequence)
    result = dict(n=2, **counts, none=sum(max(r.values()) for r in rows))
    for name, indices in (("first", (0,)), ("last", (1,)), ("both", (0, 1))):
        options = tuple(product((0, 1), repeat=len(indices)))
        private, feasible = [], []
        for row in rows:
            maxima = dict.fromkeys(options, 0)
            for blocks, v in row.items():
                token = tuple(blocks[j] for j in indices)
                maxima[token] = max(maxima[token], v)
            private.append(maxima)
            feasible.append({token for token, v in maxima.items() if v})
        result[name] = max(sum(r[token] for r in private) for token in options)
        conflict = int(all(feasible) and not feasible[0] & feasible[1])
        check(result[name] + conflict == result["none"], name, "intersection vs conditional maximum")
        result[name + "_conflicts"] = conflict
    fixed = [sum(r[i, last] for i, r in enumerate(rows)) for last in (0, 1)]
    result["own_first_min"], result["own_first_max"] = min(fixed), max(fixed)
    check(max(fixed) <= result["last"], "own first", "restricted maximum")
    return result


def score(bits):
    """Allow a separate successful guide at each receiver/window in the optimistic sensitivity."""
    tables = {g: {(a, o): bits[a, o, g] for a, o in product(ARMS, ORDERS)} for g in GUIDES}
    tables["any"] = {k: max(tables[g][k] for g in GUIDES) for k in tables["source"]}
    return {g: ceilings(t) for g, t in tables.items()}


def aggregate(group):
    data = list(group)
    return {g: {k: sum(x[g][k] for x in data) for k in data[0][g]} for g in data[0]}


def audit_cases(pairs, blocks, added=None, intact=None):
    """No defaults read the filesystem. Three-second outcomes never enter the eight-second tables."""
    mixed_keys = [(*p, a, o) for p in pairs for a, o in product(ARMS, MIXED)]
    check(blocks.keys() == set(mixed_keys), "source", "mixed grid")
    if added is not None:
        check(added.keys() == {(*k, g) for k in mixed_keys for g in ARMS}, "added", "mixed grid")
    if intact is not None:
        keys = {(*p, a, m, h, g) for p in pairs for a, m, h, g in product(ARMS, MODES.values(), (3000, 8000), GUIDES)}
        check(added is not None and intact.keys() == keys, "recovery", "intact grid")
    checks = Counter(
        pairs=len(pairs),
        distinct_pairs=sum(c["distinct"] for c in pairs.values()),
        same_guide_mixed=0,
        same_guide_intact=0,
        mixed_intact_repeats=0,
        repeated_searches=0,
        **observed_histories(pairs),
    )
    changes = {a: dict(gained=0, lost=0) for a in ARMS}
    work = {name: Counter() for name in ("blocks", "mixed-guides", "recovery")}
    results = {}
    for p, ctx in pairs.items():
        cases = {(a, o, "source"): blocks[*p, a, o] for a, o in product(ARMS, MIXED)}
        if added is not None:
            cases.update({k: added[*p, *k] for k in product(ARMS, MIXED, ARMS)})
        if intact is not None:
            cases.update(
                {(a, o, g): intact[*p, a, m, 8000, g] for a, (o, m), g in product(ARMS, MODES.items(), GUIDES)}
            )
        for (a, o, g), entry in cases.items():
            key = *p, a, o, g
            handoff_check(key, entry["row"], ctx)
            phase = "recovery" if o in MODES else "blocks" if g == "source" else "mixed-guides"
            work[phase].update(search_check(key, entry, ctx))
        consistency(p, ctx, cases, checks)
        bits = {k: int(e["row"]["finish_ms"] is not None) for k, e in cases.items()}
        if added is not None:
            for a, o in product(ARMS, MIXED):
                original = bits[a, o, "source"]
                checks["mixed_changed"] += int(any(bits[a, o, g] != original for g in ARMS))
                for g in ARMS:
                    changes[g]["gained"] += int(original == 0 and bits[a, o, g] == 1)
                    changes[g]["lost"] += int(original == 1 and bits[a, o, g] == 0)
        if intact is not None:
            results[p] = score(bits)
    check(work["blocks"]["reserve"] == 1_635_994_312, "blocks", "reserve total")
    output = dict(work={k: dict(v) for k, v in work.items() if v}, checks=dict(checks))
    if added is not None:
        check(work["mixed-guides"]["reserve"] == 3_271_988_624, "mixed-guides", "reserve total")
        check(checks["same_guide_mixed"] == 128, "mixed-guides", "coincident guide controls")
        output["changes"] = changes
    if intact is not None:
        check(checks["same_guide_intact"] == 128, "recovery", "coincident guide controls")
        tracks = {t: aggregate(r for p, r in results.items() if p[0] == t) for t in sorted({p[0] for p in pairs})}
        distinct = aggregate(results[p] for p in pairs if pairs[p]["distinct"])
        totals = aggregate(results.values())
        check(aggregate(tracks.values()) == totals, "tracks", "inconsistent totals")
        output.update(pairs=results, tracks=tracks, totals=totals, distinct=distinct)
    return output


def preflight():
    return audit_cases(*inputs())


def verify(mixed_only=False):
    pairs, blocks = inputs()
    added, params, checksum = ledger("mixed-guides")
    check_schedule(blocks, added, params)
    hashes = dict(INPUTS, **{"mixed-guides": checksum})
    intact = None
    if not mixed_only:
        intact, _, hashes["recovery"] = ledger("recovery")
    return dict(sha256=hashes, **audit_cases(pairs, blocks, added, intact))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--preflight", action="store_true")
    group.add_argument("--mixed-only", action="store_true")
    args = parser.parse_args()
    result = preflight() if args.preflight else verify(args.mixed_only)
    print(json.dumps({k: v for k, v in result.items() if k != "pairs"}, indent=2))
