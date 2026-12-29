"""Audit the three completed public nine-layout ledgers without loading game assets."""

from __future__ import annotations

import hashlib
import json
import math
import re
from bisect import bisect_right
from collections import Counter
from itertools import product
from pathlib import Path

if __package__:
    from .acg_factorial_audit import pulse_counts
else:
    from acg_factorial_audit import pulse_counts

DIRECTORY = Path(__file__).resolve().parents[1] / "results/research/acg-followup/layouts"
PLAN = "5b581e9d162b1f2c7d993d77f28255db32306c4824baf563c61b40050ba19f8b"
TRACKS = ("desert-2", "desert-4", "desert-5", "summer-1", "summer-2", "summer-3", "summer-6", "winter-2", "winter-4")
PAIRS = tuple(product(TRACKS, range(8)))
ARMS = ("standard", "once")
GUIDES = ("source", *ARMS)
HORIZONS = (3000, 8000)
MODES = ("own", "exchange")
CAP = 20_000_000
SLOTS = 129


def check(test, key, description):
    if not test:
        raise ValueError(f"{key} — {description}")


def is_hash(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def public_object(items):
    obj = dict(items)
    check(len(items) == len(obj), "JSON", "duplicate key")
    private = {"recording", "recordings", "keys", "tape", "controls", "trackData"}
    check(not obj.keys() & private, "JSON", "private field")
    return obj


def read_ledger(directory, phase):
    raw = (directory / phase / "results.json").read_bytes()
    data = json.loads(raw, object_pairs_hook=public_object)
    params = data["parameters"]
    check(data["study"] == "layouts/" + phase and data["completed"] is True, phase, "wrong or incomplete ledger")
    check(params["plan_sha256"] == PLAN and params["max_workers"] == 10, phase, "plan or worker limit")
    check(is_hash(data["manifest_sha256"]), phase, "manifest digest")
    return data, hashlib.sha256(raw).hexdigest()


def indexed(ledger, expected):
    entries = ledger["jobs"]
    order = [tuple(entry["job"]) for entry in entries]
    check(order == list(expected), ledger["study"], "missing, repeated or reordered jobs")
    for key, entry in zip(order, entries, strict=True):
        check(entry["status"] == "completed" and entry["wall_ms"] >= 0, key, "incomplete job")
    return dict(zip(order, entries, strict=True))


def streams(params):
    """Reproduce the first acceptable label using the historical list in the public ledger."""
    ring = 2**32
    inverse = pow(0x6D2B79F5, -1, ring)
    labels = params["prior_labels"]
    check(len(labels) == 1660 and labels == sorted(set(labels)), "generation", "historical streams")
    check(0 <= labels[0] <= labels[-1] < ring, "generation", "out-of-range stream")
    history = params["history_sha256"]
    check(len(history) == 9 and all(map(is_hash, history.values())), "generation", "historical digests")
    prior = [label * inverse % ring for label in labels]
    table = {pair: dict(zip(("track", "replicate"), pair, strict=True)) for pair in PAIRS}
    for phase, base in (("generation", 820_000_000), ("recovery", 870_000_000)):
        for track, rep in PAIRS:
            start = base + 100_000 * TRACKS.index(track) + 1000 * rep
            for label in range(start, start + 1000):
                point = label * inverse % ring
                if all(100_000 <= (point - other) % ring <= ring - 100_000 for other in prior):
                    prior.append(point)
                    table[track, rep][phase] = label
                    break
            else:
                raise ValueError("No stream in reserved range")
    check(params["streams"] == list(table.values()), "generation", "stream assignments")
    return table


def check_success(entry, limit, known, totals, phase):
    """Check replay accounting and recompute late crossings for every saved success."""
    row, fresh = entry["row"], entry["verification"]
    track, base, finish = row["track"], row["base_ms"], row["finish_ms"]
    key = track, row["replicate"], phase
    success = finish is not None
    check(success == (row["terminal"] == "finish"), key, "finish flag")
    check(row["verified"] is (True if success else None) and (fresh is not None) == success, key, "verification")
    check(entry["acquisition_verifier_calls"] == int(success), key, "acquisition verifier count")
    check(entry["acquisition_verification_replay_ticks"] == (finish or 0), key, "acquisition replay cost")
    if not success:
        check(row["input_sha256"] is None, key, "unsaved input")
        return
    check(is_hash(row["input_sha256"]) and 0 < finish <= limit, key, "finish digest or time")
    check(fresh["fresh_process_verified"] is True and fresh["verifier_calls"] == 1, key, "fresh verifier count")
    check(fresh["verification_replay_ticks"] == base + 2 * finish, key, "fresh replay cost")
    ref, actual = fresh["reference_crossings"], fresh["candidate_crossings"]
    check(len(ref) == len(actual), key, "checkpoint count")
    for times, end in ((ref, base), (actual, finish)):
        check(times == sorted(times) and all(0 < t <= end for t in times), key, "crossing order")
    check(known.setdefault(track, ref) == ref, key, "source crossings changed")
    source_digest = known["source", track][1]
    check(known.setdefault((track, source_digest), (base, ref)) == (base, ref), key, "source replay differs")
    signature = finish, actual
    check(known.setdefault((track, row["input_sha256"]), signature) == signature, key, "same verified tape diverges")
    late = [dict(checkpoint=i, frame=t, limit=ref[i] + 2000) for i, t in enumerate(actual) if t > ref[i] + 2000]
    check(late == fresh["strict_violations"], key, "strict crossing audit")
    totals[phase + "_late_finishes"] += bool(late)
    totals[phase + "_finishes"] += 1
    totals["acquisition_replay_ticks"] += finish
    totals["fresh_replay_ticks"] += base + 2 * finish
    totals["verifier_calls"] += 2


def decision_bounds(start, end, limit):
    """Each rollout takes at least one step. Add the observed committed distance in ticks."""
    committed = min(1000, end - start)
    return SLOTS + committed, SLOTS * min(4000, limit - start) + committed


def check_generation(pair, arms, stream, known, totals):
    standard, once = (arms[a]["row"] for a in ARMS)
    base = standard["base_ms"]
    check(0 < base <= 36965, pair, "source time")
    limit = base + 300
    counts = pulse_counts(stream, math.ceil(limit / 1000))
    check(counts[-1] < 100_000 and base + 517_000 * (len(counts) - 1) < CAP, pair, "generation reserve")
    source = base, standard["source_sha256"]
    check(known.setdefault(("source", pair[0]), source) == source and is_hash(source[1]), pair, "source changed")
    for arm, entry in arms.items():
        row = entry["row"]
        key = *pair, arm
        check((row["track"], row["replicate"], row["arm"]) == key, key, "generation labels")
        check((row["base_ms"], row["source_sha256"]) == source and row["stream"] == stream, key, "pair mismatch")
        check(row["cap"] == CAP and row["terminal"] in {"finish", "limit", "no_candidate"}, key, "generation endpoint")
        check_success(entry, limit, known, totals, "generation")
        path = row["decisions"]
        check(0 < len(path) < len(counts), key, "generation path length")
        end = path[-1]["s"] if row["terminal"] == "no_candidate" else row["finish_ms"] or limit
        first = None
        low = high = base
        for i, d in enumerate(path):
            start = 1000 * i
            check(d["s"] == start and d["draws"] == counts[i + 1], key, "generation time or Pulse draws")
            winners, choices = d["winners"], d["choices"]
            check(len(winners) == len(choices) == 5 and 0 <= d["gated"] <= SLOTS, key, "candidate pool")
            for index, representative in zip(winners, choices, strict=True):
                check(-1 <= representative <= index < SLOTS and (index < 0) == (representative < 0), key, "winner")
            check(d["selected"] == winners[int(arm == "once" and first is None)], key, "Once switch")
            check((d["selected"] == -1) == (start == end), key, "empty generation pool")
            if first is None and choices[0] != choices[1]:
                first = start
            minimum, maximum = decision_bounds(start, end, limit)
            low += minimum
            high += maximum
        check((path[-1]["selected"] == -1) == (row["terminal"] == "no_candidate"), key, "generation terminal")
        check(path[-1]["s"] <= end <= path[-1]["s"] + 1000, key, "generation endpoint time")
        check(row["draws"] == counts[len(path)] and row["first_split"] == first, key, "split or final draws")
        check(is_hash(row["path_sha256"]) and is_hash(row["prefix_sha256"]), key, "pool digest")
        if first is None or first == path[-1]["s"]:
            check(row["path_sha256"] == row["prefix_sha256"], key, "complete pool digest")
        check(low <= row["ticks"] <= high < CAP, key, "generation step bounds")
        totals["generation_ticks"] += row["ticks"]
    split = standard["first_split"]
    check(split == once["first_split"] and standard["prefix_sha256"] == once["prefix_sha256"], pair, "split pool")
    n = len(standard["decisions"]) if split is None else split // 1000 + 1
    for i in range(n):
        a, b = standard["decisions"][i], once["decisions"][i]
        check(a == dict(b, selected=a["selected"]), pair, "pool disagreement through split")
    if split is None:
        for field in ("decisions", "input_sha256", "terminal", "path_sha256", "ticks"):
            check(standard[field] == once[field], pair, "no-split divergence")
    return None if split is None else split + 1000


def check_qualification(pair, arms, q, b, known, totals):
    """Derive eligibility before inspecting the four full combinations."""
    standard = arms["standard"]["row"]
    base = standard["base_ms"]
    check((q["track"], q["replicate"]) == pair and q["stream"] == standard["stream"], pair, "qualification labels")
    check(q["b"] == b and q["base_ms"] == base, pair, "cut or source time")
    reasons = []
    for arm, entry in arms.items():
        finish = entry["row"]["finish_ms"]
        if finish is None:
            reasons.append(arm + "_no_finish")
        else:
            if entry["verification"]["strict_violations"]:
                reasons.append(arm + "_late_crossing")
            if b is not None and finish <= b + 8000:
                reasons.append(arm + "_insufficient_tape")
    if b is None:
        reasons.append("no_disagreement")
    check(q["eligible"] is (not reasons) and q["exclusion_reasons"] == reasons, pair, "qualification decision")
    geom = q["geometry"]
    if reasons:
        check(geom is None and not q["full"] and q["ticks"] == q["cut_ticks"] == 0, pair, "ineligible activity")
        return
    cut = geom["cut"]
    check(0 < geom["prefix_differing_ticks"] <= 1000, pair, "prefix byte count")
    check(cut["standard"]["prefix_sha256"] != cut["once"]["prefix_sha256"], pair, "identical prefixes")
    check(
        math.isfinite(geom["distance_m"]) and geom["distance_m"] >= 0 and 0 <= geom["heading_deg"] <= 180,
        pair,
        "cut geometry",
    )
    source = geom["source_prefix_sha256"]
    check(is_hash(source) and known.setdefault((pair[0], b), source) == source, pair, "source prefix")
    for arm in ARMS:
        c = cut[arm]
        check(all(is_hash(c[f + "_sha256"]) for f in ("prefix", "state", "position")), pair, "cut digests")
        check(c["matches_source"] is (c["prefix_sha256"] == source), pair, "source prefix overlap")
        times = arms[arm]["verification"]["candidate_crossings"]
        check(c["checkpoint"] == bisect_right(times, b), pair, "cut checkpoint")
    windows = geom["windows"]
    for h in HORIZONS:
        w = windows[str(h)]
        check(all(is_hash(w[g]) for g in GUIDES), pair, "window digests")
        check(known.setdefault((pair[0], b, h), w["source"]) == w["source"], pair, "source window")
        check(
            0 <= w["differing_ticks"] <= h and (w["standard"] == w["once"]) == (w["differing_ticks"] == 0),
            pair,
            "playback window differences",
        )
        totals[f"identical_windows_{h}_pairs"] += w["differing_ticks"] == 0
    check(
        0 <= windows["8000"]["differing_ticks"] - windows["3000"]["differing_ticks"] <= 5000,
        pair,
        "inconsistent nested windows",
    )
    full = {}
    effort = 0
    for (receiver, donor), entry in zip(product(ARMS, repeat=2), q["full"], strict=True):
        row = entry["row"]
        key = *pair, receiver, donor
        check(tuple(row[f] for f in ("track", "replicate", "receiver", "donor")) == key, key, "whole labels")
        check(row["base_ms"] == base and row["b"] == b and row["terminal"] in {"finish", "limit"}, key, "whole replay")
        check_success(entry, base + 2000, known, totals, "whole")
        check(row["end_frame"] == (row["finish_ms"] or base + 2000), key, "whole end")
        check(is_hash(row["lock_sha256"]), key, "whole suffix digest")
        original = arms[receiver]["row"]
        first = row["first_difference_ms"]
        if first is None:
            check(
                (row["input_sha256"], row["finish_ms"]) == (original["input_sha256"], original["finish_ms"]),
                key,
                "identical playback diverges",
            )
        else:
            check(
                receiver != donor and 0 <= first < min(row["end_frame"], original["finish_ms"]) - b,
                key,
                "first changed tick",
            )
            check(row["input_sha256"] != original["input_sha256"], key, "changed playback digest")
        if receiver != donor:
            for h in HORIZONS:
                check(
                    (first is not None and first < h) == (windows[str(h)]["differing_ticks"] > 0),
                    key,
                    "first difference vs window",
                )
        full[receiver, donor] = row
        effort += row["end_frame"]
    for donor in ARMS:
        check(len({full[r, donor]["lock_sha256"] for r in ARMS}) == 1, pair, "whole suffix changed")
    check(q["cut_ticks"] == 2 * b and q["ticks"] == effort + 2 * b, pair, "qualification cost")
    totals["cut_ticks"] += 2 * b
    totals["whole_ticks"] += effort
    totals["cuts_after_2s"] += b > 2000
    return full


def check_search(row, key, counts, totals):
    """Bound every pool and separate reference, playback, rollout and commitment work."""
    limit, start = row["limit_ms"], row["b"] + row["h"]
    frame, end = row["handoff"]["frame"], row["end_frame"]
    terminal, path = row["terminal"], row["path"]
    setup = row["reference_ticks"]
    check(
        row["cap"] == CAP and setup + start + math.ceil((limit - start) / 1000) * 517_000 < CAP, key, "recovery reserve"
    )
    check(row["draws"] == counts[start // 1000], key, "skipped draws")
    if terminal == "finish":
        check(end == row["finish_ms"], key, "finish time")
    elif terminal == "no_candidate":
        check(path and end == path[-1]["a"], key, "empty pool time")
    elif terminal == "limit":
        check(end == limit, key, "final cap")
    else:
        check(terminal == "deadline" and not path, key, "invalid terminal")
    if path:
        last = path[-1]["a"]
        check(end == last if terminal == "no_candidate" else last < end <= last + 1000, key, "last pool")
    else:
        check(end == frame, key, "exit during playback")
    ticks = setup + frame
    for i, step in enumerate(path):
        a = start + 1000 * i
        check(step["a"] == a < limit and -1 <= step["index"] < SLOTS, key, "decision time or index")
        check((step["index"] < 0) == (a == end), key, "empty pool")
        check(step["draws"] == counts[a // 1000 + 1], key, "decision draws")
        low, high = decision_bounds(a, end, limit)
        check(low <= step["steps"] <= high, key, "pool step bounds")
        ticks += step["steps"]
        if min(a + 4000, limit) > row["guide_ms"] + 4000:
            totals["pools_past_guide_window"] += 1
            totals["empty_pools_past_guide_window"] += step["index"] < 0
    check(ticks == row["ticks"] <= CAP, key, "recovery step sum")
    totals["reference_ticks"] += setup
    totals["playback_ticks"] += frame
    totals["rollout_ticks"] += ticks - setup - end
    totals["commitment_ticks"] += end - frame
    totals["recovery_ticks"] += ticks


def check_recovery(key, entry, arms, q, full, stream, counts, known, totals):
    track, _, receiver, mode, h, guide = key
    row = entry["row"]
    check(tuple(row[f] for f in ("track", "replicate", "receiver", "mode", "h", "guide")) == key, key, "labels")
    donor = receiver if mode == "own" else next(a for a in ARMS if a != receiver)
    b, base = q["b"], q["base_ms"]
    limit, stop = base + 300, b + h
    check((row["donor"], row["stream"], row["b"], row["base_ms"]) == (donor, stream, b, base), key, "inputs")
    check(row["limit_ms"] == limit, key, "source-relative cap")
    check_success(entry, limit, known, totals, "recovery")
    guides = {a: (e["row"]["finish_ms"], e["row"]["input_sha256"]) for a, e in arms.items()}
    guides["source"] = base, arms["standard"]["row"]["source_sha256"]
    check((row["guide_ms"], row["guide_sha256"]) == guides[guide], key, "guide identity")
    check(row["reference_ticks"] == sum(t for t, _ in guides.values()), key, "reference cost")
    check(row["guide_window_covers_final"] is (limit <= row["guide_ms"] + 4000), key, "alignment range")
    totals["jobs_with_short_guide_window"] += not row["guide_window_covers_final"]
    limits = [t + 2000 for t in known[track]]
    check(row["checkpoint_limits"] == limits, key, "source checkpoint limits")
    geom = q["geometry"]
    w, cut = geom["windows"][str(h)], geom["cut"]
    check(
        row["prefix_sha256"] == cut[receiver]["prefix_sha256"] and row["lock_sha256"] == w[donor],
        key,
        "prefix or scheduled playback",
    )
    check(row["lock_matches_guide"] is (w[donor] == w[guide]), key, "window coincidence")
    hand = row["handoff"]
    frame, cp = hand["frame"], hand["checkpoint"]
    early, locked = hand["early"], hand["finished_during_playback"]
    check(
        b <= frame <= stop and 0 <= cp <= len(limits) and -180 <= hand["heading_deg"] <= 180,
        key,
        "handoff measurements",
    )
    check(all(is_hash(hand[f + "_sha256"]) for f in ("state", "input", "position")), key, "handoff digests")
    check(
        early is (row["terminal"] == "deadline") and locked is (not row["path"] and row["terminal"] == "finish"),
        key,
        "playback terminal",
    )
    check(bool(row["path"]) == (not early and not locked), key, "search after playback")
    check(early is (not locked and cp < len(limits) and frame > limits[cp]), key, "checkpoint status")
    whole = full[receiver, donor]
    if early:
        check(frame == limits[cp] + 1 and frame < whole["end_frame"], key, "deadline exit time")
    elif locked:
        check(
            frame == whole["finish_ms"] and hand["input_sha256"] == row["input_sha256"] == whole["input_sha256"],
            key,
            "finish during playback",
        )
    else:
        check(frame == stop < whole["end_frame"], key, "handoff time")
    expected = None
    if row["path"]:
        guide_prefix = geom["source_prefix_sha256"] if guide == "source" else cut[guide]["prefix_sha256"]
        expected = row["prefix_sha256"] == guide_prefix and w[donor] == w[guide]
    check(row["prefix_through_handoff_matches_guide"] is expected, key, "whole prefix coincidence")
    if mode == "own":
        actual = arms[receiver]["verification"]["candidate_crossings"]
        check(row["path"] and cp == bisect_right(actual, frame), key, "own playback differs from original")
    check_search(row, key, counts, totals)


def check_matches(jobs, pair, totals):
    """Check identical exposed handoffs, same-window controls and nested playback."""
    for receiver, mode, h in product(ARMS, MODES, HORIZONS):
        key = *pair, receiver, mode, h
        rows = [jobs[*key, g]["row"] for g in GUIDES]
        hand = rows[0]["handoff"]
        check(all(r["handoff"] == hand for r in rows), key, "guide-dependent handoff")
        identical = {}
        for row in rows:
            tape = row["guide_sha256"]
            capture = row["guide"] == "source" and row["terminal"] == "limit"
            check(("cutoff" in row) == capture, key, "source-only cutoff capture")
            if capture:
                saved = row["cutoff"]
                check(saved["frame"] == row["end_frame"] and not saved["finished"], key, "cutoff frame")
                check(
                    all(
                        is_hash(saved[k])
                        for k in (
                            "input_sha256",
                            "state_sha256",
                            "fields_sha256",
                            "handoff_fields_sha256",
                            "recording_sha256",
                        )
                    ),
                    key,
                    "missing cutoff digest",
                )
            result = {k: v for k, v in row.items() if k not in {"guide", "cpu_us", "wall_ms", "cutoff"}}
            check(identical.setdefault(tape, result) == result, key, "same guide under a different label diverges")
        totals["matched_playbacks"] += 1
        totals["playback_deadlines"] += hand["early"]
        totals["playback_finishes"] += hand["finished_during_playback"]
        totals["searched_handoffs"] += bool(rows[0]["path"])
        if h == 8000:
            short = jobs[*pair, receiver, mode, 3000, "source"]["row"]
            if short["path"]:
                check(hand["frame"] > short["handoff"]["frame"], key, "nested playback time")
            else:
                check(hand == short["handoff"], key, "earlier playback exit disappeared")
    for receiver, h, guide in product(ARMS, HORIZONS, GUIDES):
        own, other = (jobs[*pair, receiver, mode, h, guide]["row"] for mode in MODES)
        same = own["lock_sha256"] == other["lock_sha256"]
        check(
            same == (own["handoff"]["input_sha256"] == other["handoff"]["input_sha256"]),
            pair,
            "scheduled and applied window equality",
        )
        if same:
            ignore = {"mode", "donor", "wall_ms", "cpu_us"}
            left = {k: v for k, v in own.items() if k not in ignore}
            right = {k: v for k, v in other.items() if k not in ignore}
            check(left == right, pair, "same-window control changed")


def verify(directory=DIRECTORY):
    """Return audit totals on success. Require all three completed public phase ledgers."""
    directory = Path(directory)
    generation, gd = read_ledger(directory, "generation")
    qualification, qd = read_ledger(directory, "qualification")
    recovery, rd = read_ledger(directory, "recovery")
    gp, qp, rp = (ledger["parameters"] for ledger in (generation, qualification, recovery))
    check(
        qp["generation_sha256"] == gd == rp["generation_sha256"] and rp["qualification_sha256"] == qd,
        "ledgers",
        "phase digest links",
    )
    check(qp["generation_manifest"] == generation["manifest_sha256"], "ledgers", "generation manifest link")
    check(qp["arms"] == list(ARMS) and qp["replay_allowance_ms"] == 2000, "qualification", "full replay design")
    check(gp["cap"] == rp["cap"] == CAP and rp["guides"] == list(GUIDES), "ledgers", "cap or reference order")
    seeds = streams(gp)
    generated = indexed(generation, ((*p, a) for p in PAIRS for a in ARMS))
    qualifiers = indexed(qualification, PAIRS)
    totals, known, eligible = Counter(), {}, {}
    by_track = dict.fromkeys(TRACKS, 0)
    for pair in PAIRS:
        arms = {a: generated[*pair, a] for a in ARMS}
        b = check_generation(pair, arms, seeds[pair]["generation"], known, totals)
        q = qualifiers[pair]["qualification"]
        full = check_qualification(pair, arms, q, b, known, totals)
        if full:
            eligible[pair] = arms, q, full
            by_track[pair[0]] += 1
    check(eligible, "recovery", "empty selected panel cannot support a recovery estimate")
    order = sorted(eligible, key=lambda p: (-eligible[p][1]["base_ms"], p))
    cells = tuple(product(ARMS, MODES, HORIZONS, GUIDES))
    recovered = indexed(recovery, ((*p, *c) for p in order for c in cells))
    for pair in order:
        arms, q, full = eligible[pair]
        stream = seeds[pair]["recovery"]
        counts = pulse_counts(stream, math.ceil((q["base_ms"] + 300) / 1000))
        check(counts[-1] < 100_000, pair, "recovery draws")
        for cell in cells:
            key = *pair, *cell
            check_recovery(key, recovered[key], arms, q, full, stream, counts, known, totals)
        check_matches(recovered, pair, totals)
    for field in (
        "generation_late_finishes",
        "whole_late_finishes",
        "recovery_late_finishes",
        "recovery_finishes",
        "pools_past_guide_window",
        "empty_pools_past_guide_window",
    ):
        totals.setdefault(field, 0)
    return {
        "sha256": {"generation": gd, "qualification": qd, "recovery": rd},
        "generation_jobs": len(generated),
        "attempted_pairs": len(qualifiers),
        "eligible_pairs": len(eligible),
        "eligible_by_track": by_track,
        "whole_replays": 4 * len(eligible),
        "recovery_jobs": len(recovered),
        "counts": dict(totals),
    }


if __name__ == "__main__":
    try:
        print(json.dumps(verify(), indent=2, sort_keys=True))
    except (FileNotFoundError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise SystemExit(f"Layout audit incomplete or failed — {exc}") from exc
