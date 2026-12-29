"""Verify the four-segment acquisition from reduced numerical records only.

The original layout auditors supply the qualified cohort and reproduce Pulse.
No acquisition module or simulator is imported. Digest consistency is testable
without the private controls, but the underlying bytes cannot be authenticated.
"""

from __future__ import annotations

import hashlib
import json
import math
from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass
from itertools import combinations, product
from pathlib import Path

if __package__:
    from . import acg_blocks_audit as old
else:
    import acg_blocks_audit as old

layout = old.audit
check = layout.check
DIRECTORY = old.LAYOUTS
PLAN = "38766f68d3338d9957f970e2879f2611773b736c3e86522a61f7b43b5fe81f84"
SCHEDULE = "5e193d4ed5254c2b592caf05cde24b1ee4549b3f1d4280e7b6e00c1829f10da8"
RECOVERY = "03d95a3cb0bdbbae178616dc76bbbdd57146d973f4a026c29c28195b6ad6d3cd"
MAXIMUM, RESERVE = 13_714_855, 9_815_965_872
ARMS = ("standard", "once")
DONORS = dict(zip("AB", ARMS, strict=True))
WINDOWS = tuple(map("".join, product("AB", repeat=4)))
ANCHORS = ("AAAA", "AABB", "BBAA", "BBBB")
ORDERS = tuple(w for w in WINDOWS if w not in ANCHORS)
COMMON = (
    "track replicate receiver donor mode b h base_ms stream prefix_sha256 reference_ticks "
    "guide guide_ms guide_sha256 guide_window_covers_final limit_ms checkpoint_limits cap draws windows_sha256"
).split()
REPLAY = "handoff choice path terminal ticks end_frame finish_ms input_sha256 verified".split()


@dataclass(frozen=True)
class Reference:
    schedule: list
    parameters: dict
    cases: dict
    anchors: dict
    draws: dict
    known: dict


def reserve(q):
    limit, handoff = q["base_ms"] + 300, q["b"] + 8000
    return 7 * limit + handoff + 517_000 * math.ceil((limit - handoff) / 1000)


def reference(directory=DIRECTORY):
    """Validate all 432 earlier observations before considering new outcomes."""
    check(old.digest(old.PLANS / "segments-plan.md") == PLAN, "segments", "study plan")
    hashes, pairs, cases, known, probes, mixed, pure = old.verify_inputs(Path(directory), mixed_only=False)
    check(hashes["recovery"] == RECOVERY, "segments", "recovery ledger")
    anchors, draws, signatures, work = {}, {}, {}, Counter()
    for p in pairs:
        q, arms, full, seed = cases[p]
        counts = draws[p] = layout.pulse_counts(seed, math.ceil((q["base_ms"] + 300) / 1000))
        check(counts[-1] < 100_000, p, "draw interval")
        for arm in ARMS:
            prefix = *p, arm
            for mode in ("own", "exchange"):
                key = *prefix, mode, 8000, "source"
                e = pure[key]
                layout.check_recovery(key, e, arms, q, full, seed, counts, known, work)
                for field in ("prefix_sha256", "lock_sha256", "handoff", "choice"):
                    check(e["row"][field] == probes[key[:-1]]["row"][field], key, "original handoff")
                code = "AAAA" if e["row"]["donor"] == "standard" else "BBBB"
                anchors[*prefix, code] = e
            for order in ("OB", "BO"):
                key = *prefix, order
                e = mixed[key]
                old.check_attempt(key, e, cases[p], counts, known, signatures, work)
                code = "AABB" if e["row"]["block_donors"][0] == "standard" else "BBAA"
                anchors[*prefix, code] = e
    check(len(anchors) == 432, "segments", "anchor coverage")
    ordered = sorted(cases, key=lambda p: (-cases[p][0]["base_ms"], p))
    jobs = [(*p, arm, code) for p, arm, code in product(ordered, ARMS, ORDERS)]
    encoded = (json.dumps(jobs, separators=(",", ":")) + "\n").encode()
    check(hashlib.sha256(encoded).hexdigest() == SCHEDULE, "segments", "planned schedule")
    bounds = [reserve(cases[j[:2]][0]) for j in jobs]
    check(len(jobs) == 1296 and max(bounds) == MAXIMUM and sum(bounds) == RESERVE, "segments", "reserve")
    params = dict(
        max_workers=8, plan_sha256=PLAN, parent_sha256=dict(blocks=old.BLOCKS, recovery=RECOVERY),
        qualification_sha256=hashes["qualification"], cap=20_000_000, guide="source", h=8000,
        block_ms=2000, orders=list(ORDERS), max_steps=MAXIMUM, total_reserve=RESERVE,
    )
    return Reference(jobs, params, cases, anchors, draws, known)


def _ints(values, job):
    check(all(type(x) is int and x >= 0 for x in values), job, "expected nonnegative integers")


def _bind(known, field, index, value, job):
    check(known.setdefault((field, index), value) == value, job, "inconsistent " + field)


def _digest_map(known, field, digest, parts, job):
    """Check both directions. Equal concatenations must have equal constituents."""
    check(layout.is_hash(digest), job, "malformed " + field)
    _bind(known, field + " parts", digest, tuple(parts), job)
    _bind(known, field + " signature", tuple(parts), digest, job)


def _split(job, panel, ref, known):
    """Derive block identities for all 16 labels, including the older arms."""
    p = job[:2]
    q, _, full, _ = ref.cases[p]
    prior = ref.anchors[*p, "standard", "AABB"]["row"]
    split = panel["source_blocks_sha256"]
    diff = panel["between_tape_changes"]
    check(set(split) == set(layout.GUIDES), p, "missing source slices")
    check(len(diff) == 4, p, "block count")
    _ints(diff, p)
    for g in layout.GUIDES:
        parts = split[g]
        check(len(parts) == 4 and all(map(layout.is_hash, parts)), p, "source digest")
        for i, half in enumerate(prior["source_blocks_sha256"][g]):
            _digest_map(known, "half", half, parts[2*i:2*i+2], p)
        _digest_map(known, "lock", prior["windows_sha256"][g], parts, p)
    for i, n in enumerate(diff):
        a, b = (split[arm][i] for arm in ARMS)
        check(n <= 2000 and (n == 0) == (a == b), p, "block differences")
        _bind(known, "tick differences", tuple(sorted((a, b))), n, p)
    check([sum(diff[:2]), sum(diff[2:])] == prior["between_tape_changes"], p, "original counts")
    n3 = q["geometry"]["windows"]["3000"]["differing_ticks"]
    check(0 <= n3-diff[0] <= 1000 and 0 <= sum(diff[:2])-n3 <= 1000, p, "three-second count")
    first = full["standard", "once"]["first_difference_ms"]
    check(first == full["once", "standard"]["first_difference_ms"], p, "first differing input")
    check(0 <= first < 2000 and 1 <= diff[0] <= 2000-first, p, "first block changes")
    anchors = {w: ref.anchors[*p, "standard", w]["row"]["lock_sha256"] for w in ANCHORS}
    parts = {w: [split[DONORS[c]][i] for i, c in enumerate(w)] for w in WINDOWS}
    for w in ANCHORS:
        other = ref.anchors[*p, "once", w]["row"]
        check(other["lock_sha256"] == anchors[w], p, "receiver-dependent anchor")
        _digest_map(known, "lock", anchors[w], parts[w], p)
    return parts, anchors


def _exposure(job, r, diff, parts, known):
    arm, w = job[2:]
    frame = r["handoff"]["frame"]
    elapsed = frame - r["b"]
    check(0 <= elapsed <= 8000, job, "playback length")
    played = [min(2000, max(0, elapsed - 2000*i)) for i in range(4)]
    donors = [DONORS[c] for c in w]
    borrowed = [i for i, g in enumerate(donors) if g != arm]
    check(r["block_donors"] == donors and r["block_sha256"] == parts[w], job, "absolute suppliers")
    _digest_map(known, "lock", r["lock_sha256"], parts[w], job)
    _ints(r["played_block_ticks"], job)
    check(r["played_block_ticks"] == played, job, "played durations")
    check(r["planned_borrowed_ticks"] == 2000*len(borrowed), job, "scheduled borrowed ticks")
    check(r["planned_changed_ticks"] == sum(diff[i] for i in borrowed), job, "scheduled changes")
    check(r["actual_borrowed_ticks"] == sum(played[i] for i in borrowed), job, "played borrowed ticks")
    changes = r["actual_changed_ticks"]
    least = sum(max(0, diff[i] + played[i] - 2000) for i in borrowed)
    most = sum(min(diff[i], played[i]) for i in borrowed)
    check(least <= changes <= most, job, "played changes")
    pure = r["pure_history_sha256"]
    check(set(pure) == set(ARMS) and all(map(layout.is_hash, pure.values())), job, "pure histories")
    applied = r["handoff"]["input_sha256"]
    check((applied == pure[arm]) == (changes == 0), job, "own history")
    for label, donor in DONORS.items():
        _bind(known, "pure history", (*job[:3], frame, donor), pure[donor], job)
        if all(parts[w][i] == parts[label*4][i] for i in range(4) if played[i]):
            check(applied == pure[donor], job, "unchanged played controls")
    match = r["lock_sha256"] == r["windows_sha256"]["source"]
    check(r["lock_matches_guide"] is match, job, "guide match")


def _handoff(job, r, q, arms, known):
    hand = r["handoff"]
    frame, cp = hand["frame"], hand["checkpoint"]
    limits = [t + 2000 for t in known[job[0]]]
    _ints([frame, cp, *r["checkpoint_limits"]], job)
    check(r["checkpoint_limits"] == limits, job, "source checkpoint deadlines")
    cut = q["geometry"]["cut"][job[2]]
    check(cut["checkpoint"] <= cp <= len(limits), job, "checkpoint progress")
    check(-180 <= hand["heading_deg"] <= 180, job, "heading")
    check(all(layout.is_hash(hand[k+"_sha256"]) for k in ("state", "input", "position")), job, "handoff")
    locked = r["terminal"] == "finish" and not r["path"]
    early = not locked and cp < len(limits) and frame > limits[cp]
    check(hand["finished_during_playback"] is locked and hand["early"] is early, job, "playback status")
    check((r["terminal"] == "deadline") == early and bool(r["path"]) == (not locked and not early), job, "guard")
    if early:
        check(frame == limits[cp] + 1, job, "first forbidden tick")
    elif locked:
        check(hand["input_sha256"] == r["input_sha256"], job, "playback finish")
    else:
        check(frame == q["b"] + 8000, job, "release time")
    match = cut["matches_source"] and r["lock_matches_guide"]
    check(r["prefix_through_handoff_matches_guide"] is (match if r["path"] else None), job, "guide history")
    old.check_presearch(job, r, arms, q["base_ms"])


def _attempt(job, entry, ref, first, parts, anchors, known, work):
    q, arms, _, stream = ref.cases[job[:2]]
    parent = ref.anchors[*job[:3], "AABB"]
    r, old_row = entry["row"], parent["row"]
    check(entry.keys() == parent.keys(), job, "job fields")
    check(set(r) == set(old_row) | {"source_halves_sha256", "anchors_sha256"}, job, "row fields")
    check(r["handoff"].keys() == old_row["handoff"].keys(), job, "handoff fields")
    check(r["order"] == job[-1] and r["stream"] == stream, job, "order or stream")
    check(all(r[k] == old_row[k] for k in COMMON), job, "changed inputs")
    check(r["source_halves_sha256"] == old_row["source_blocks_sha256"], job, "original halves")
    check(r["anchors_sha256"] == anchors, job, "anchor locks")
    check(r["source_blocks_sha256"] == first["source_blocks_sha256"], job, "changed slices")
    check(r["between_tape_changes"] == first["between_tape_changes"], job, "changed block counts")
    _ints([entry["job"][1], entry["wall_ms"], entry["acquisition_verifier_calls"],
           entry["acquisition_verification_replay_ticks"], *r["between_tape_changes"]], job)
    _ints((r[k] for k in (
        "replicate b h base_ms stream reference_ticks guide_ms limit_ms cap draws ticks end_frame cpu_us wall_ms "
        "planned_borrowed_ticks planned_changed_ticks actual_borrowed_ticks actual_changed_ticks"
    ).split()), job)
    check(r["cpu_us"] > 0 and r["wall_ms"] <= 5_400_000 and r["guide_window_covers_final"] is True, job, "timing")
    _exposure(job, r, first["between_tape_changes"], parts, known)
    _handoff(job, r, q, arms, known)
    for d in r["path"]:
        check(set(d) == {"a", "draws", "steps", "index"} and type(d["index"]) is int, job, "decision")
        _ints([d["a"], d["draws"], d["steps"]], job)
    layout.check_search(r, job, ref.draws[job[:2]], work)
    layout.check_success(entry, r["limit_ms"], known, work, "segments")
    fresh, finish = entry["verification"], r["finish_ms"]
    if finish is not None:
        _ints([finish, fresh["cpu_us"], fresh["wall_ms"], fresh["verifier_calls"], fresh["verification_replay_ticks"],
               *fresh["reference_crossings"], *fresh["candidate_crossings"]], job)
        check(fresh["cpu_us"] > 0 and fresh["wall_ms"] <= 300_000, job, "fresh check timing")
        times = fresh["candidate_crossings"]
        hand = r["handoff"]
        check(bisect_right(times, hand["frame"]) == hand["checkpoint"], job, "handoff checkpoint")
        saved = arms[job[2]]["verification"]["candidate_crossings"]
        same = next(i for i, g in enumerate(r["block_donors"]) if g != job[2])
        until = r["b"] + same * 2000
        check([t for t in times if t <= until] == [t for t in saved if t <= until], job, "own prefix crossings")
        work["late_crossings"] += len(fresh["strict_violations"])
    direct = r["base_ms"] + 3*finish if finish is not None else 0
    check(r["ticks"] + direct <= reserve(q) <= MAXIMUM, job, "step reserve")
    work["reserve"] += reserve(q)
    work["jobs"] += 1
    work[old.stage(r)] += 1


def _profile(p, case, diff, families):
    """Recover cumulative differences wherever a truncated borrowed block gives a count."""
    q, _, full, _ = case
    first = full["standard", "once"]["first_difference_ms"]
    counts = {i*2000: sum(diff[:i]) for i in range(5)}
    counts[3000] = q["geometry"]["windows"]["3000"]["differing_ticks"]
    counts[first], counts[first+1] = 0, 1
    for arm, cells in families.items():
        for w, entry in cells.items():
            r = entry["row"]
            elapsed = r["handoff"]["frame"] - q["b"]
            k, partial = divmod(elapsed, 2000)
            if not partial or "actual_changed_ticks" not in r or DONORS[w[k]] == arm:
                continue
            # Changes previously missed by keeping blocks own must be added back.
            total = r["actual_changed_ticks"] + sum(diff[i] for i in range(k) if DONORS[w[i]] == arm)
            check(counts.setdefault(elapsed, total) == total, p, "partial changes disagree")
    times = sorted(counts)
    for a, b in zip(times, times[1:]):
        check(0 <= counts[b]-counts[a] <= b-a, p, "impossible partial changes")
    return counts


def _history(prefix, cells, parts, counts, known, work):
    """Within each stream and opening compare all 120 unordered pairs of histories."""
    for w, entry in cells.items():
        r = entry["row"]
        frame, applied = r["handoff"]["frame"], r["handoff"]["input_sha256"]
        if w in ("AAAA", "BBBB"):
            _bind(known, "pure history", (*prefix, frame, DONORS[w[0]]), applied, prefix)
        if "pure_history_sha256" in r:
            for arm, digest in r["pure_history_sha256"].items():
                _bind(known, "pure history", (*prefix, frame, arm), digest, prefix)
        if frame == r["b"] + 8000:
            _digest_map(known, "full history", applied, (r["prefix_sha256"], r["lock_sha256"]), prefix)
        if entry["verification"]:
            times = entry["verification"]["candidate_crossings"]
            for i in range(5):
                boundary = r["b"] + 2000*i
                if boundary <= frame:
                    index = r["track"], r["prefix_sha256"], tuple(parts[w][:i])
                    _bind(known, "prefix crossings", index, tuple(t for t in times if t <= boundary), prefix)
    for u, v in combinations(WINDOWS, 2):
        left, right = cells[u]["row"], cells[v]["row"]
        a, b = left["handoff"], right["handoff"]
        identical = a["input_sha256"] == b["input_sha256"]
        planned = parts[u] == parts[v]
        played = min(a["frame"], b["frame"]) - left["b"]
        full, partial = divmod(played, 2000)
        if parts[u][:full] != parts[v][:full]:
            check(not identical, prefix, "different played blocks")
        elif not partial or parts[u][full] == parts[v][full]:
            check(identical, prefix, "same history through earliest stop")
        elif played in counts:
            check(identical == (counts[played] == counts[full*2000]), prefix, "partial block identity")
        if identical:
            check(all(left[k] == right[k] for k in REPLAY), prefix, "equal history changed outcome")
        work["same_window_pairs"] += int(planned)
        work["same_stop_only_pairs"] += int(identical and not planned)


def _audit(doc, ref):
    check(set(doc) == {"study", "manifest_sha256", "parameters", "jobs", "completed"}, "segments", "fields")
    check(doc["study"] == "layouts/segments" and doc["completed"] is True, "segments", "unfinished or wrong ledger")
    check(layout.is_hash(doc["manifest_sha256"]), "segments", "manifest digest")
    check(doc["parameters"] == ref.parameters, "segments", "parameters or upstream links")
    entries = layout.indexed(doc, ref.schedule)
    work, known = Counter(), ref.known.copy()
    counts = Counter()
    for p in ref.cases:
        first = entries[*p, "standard", ORDERS[0]]["row"]
        parts, anchors = _split(p, first, ref, known)
        n = len(set(map(tuple, parts.values())))
        check(n == 2 ** sum(d > 0 for d in first["between_tape_changes"]), p, "window multiplicity")
        counts[n] += 1
        families = {}
        for arm in ARMS:
            prefix = *p, arm
            cells = families[arm] = {w: ref.anchors[*prefix, w] for w in ANCHORS}
            for w in ORDERS:
                job = *prefix, w
                cells[w] = entries[job]
                _attempt(job, entries[job], ref, first, parts, anchors, known, work)
        profile = _profile(p, ref.cases[p], first["between_tape_changes"], families)
        for arm, cells in families.items():
            _history((*p, arm), cells, parts, profile, known, work)
    replay = work["acquisition_replay_ticks"] + work["fresh_replay_ticks"]
    ticks, wins = work["recovery_ticks"], work["segments_finishes"]
    check(work["jobs"] == 1296 == sum(work[s] for s in old.STAGES), "segments", "stage counts")
    check(wins == work["finish"] + work["playback_finish"], "segments", "success count")
    check(work["verifier_calls"] == 2*wins and work["reserve"] == RESERVE, "segments", "work coverage")
    check(ticks == sum(work[s+"_ticks"] for s in ("reference", "playback", "rollout", "commitment")),
          "segments", "work partition")
    return dict(
        jobs=work["jobs"], finishes=wins, late_crossings=work["late_crossings"],
        late_finishes=work["segments_late_finishes"], charged=ticks+replay, replay=replay,
        ticks=ticks, reserve=work["reserve"], stages={s: work[s] for s in old.STAGES},
        distinct_windows_per_pair=dict(sorted(counts.items())),
        same_window_pairs=work["same_window_pairs"], same_stop_only_pairs=work["same_stop_only_pairs"],
        manifest_sha256=doc["manifest_sha256"], plan_sha256=PLAN,
    )


def audit(doc, ref):
    """Audit a full parsed ledger. A malformed or inconsistent record raises ValueError."""
    try:
        return _audit(doc, ref)
    except (KeyError, IndexError, TypeError, AttributeError, OverflowError) as exc:
        raise ValueError("malformed segment ledger") from exc


def verify(directory=DIRECTORY):
    """Check the closed acquisition. Summary charges exclude the anchors and dual verifiers."""
    directory = Path(directory)
    return audit(old.read(directory / "segments/results.json"), reference(directory))


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2, sort_keys=True))
