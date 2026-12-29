"""Numerical audit of the extra two-second windows on the Fresh cohort.

Read only the public generation, qualification, probes, decisions and play
records and the completed four-block ledger. Reconstruct the full grid per
opening. Count only the 1,656 added attempts in the acquisition budget.
Digests allow consistency checks but cannot authenticate the private inputs.
"""

from __future__ import annotations

import hashlib
import json
import math
from bisect import bisect_right
from collections import Counter
from itertools import product
from pathlib import Path

if __package__:
    from . import acg_fast_audit as fast
    from . import acg_segments_audit as blocks
else:
    import acg_fast_audit as fast
    import acg_segments_audit as blocks

DIRECTORY = fast.DIRECTORY
PLAN_PATH = Path(__file__).resolve().parents[1] / "docs/research/acg-followup/fast/segments-plan.md"
PLAN = "198ef591e7d060189f7744fa988b4e34fbe4f113725808296f44e12795796340"
SCHEDULE = "3ce683adfb88c09ea95b71342984d3ae2440e5e345e87fd62785a26bc7c8b9b3"
PARENT = "32d911671a49a8376ae71cd186b454044aca5b6d082f2eb1944f5e5e0554ca22"
DECISIONS = "a90717359c382799a9401b092690e65165460755729e3fd408ed5bebaa6efacd"
QUALIFICATION = "b6ffbf93afa5c0a04cb1b14a96c4dd515d5e046160bbb612266bbda272e8e48c"
MAXIMUM, RESERVE = 21_555_139, 14_034_380_784
ARMS, ANCHORS, ORDERS = fast.ARMS, blocks.ANCHORS, blocks.ORDERS
check, expect = fast._require, fast._expect


def reference(directory=DIRECTORY):
    """Validate the original chain and convert receiver-relative controls to absolute suppliers."""
    directory = Path(directory)
    check(hashlib.sha256(PLAN_PATH.read_bytes()).hexdigest() == PLAN, "fast/segments", "plan changed")
    original = fast._Audit()
    for stage in ("generation", "qualification", "probes", "decisions", "play"):
        doc = fast._read(directory / ("decisions.json" if stage == "decisions" else stage + "/results.json"))
        getattr(original, stage)(doc)
    expect(
        original.links, "original", play_sha256=PARENT, qualification_sha256=QUALIFICATION, decisions_sha256=DECISIONS
    )
    anchors, cases, draws = {}, {}, {}
    for item in doc["jobs"]:
        track, rep, arm, relative = item["job"]
        row = item["row"]
        code = "".join("AA" if g == "standard" else "BB" for g in row["block_donors"])
        own = "A" if arm == "standard" else "B"
        reciprocal = "B" if own == "A" else "A"
        check(code == "".join(2 * (own if s == "O" else reciprocal) for s in relative), item["job"], "anchor order")
        anchors[track, rep, arm, code] = item
    for p, q in original.eligible.items():
        full = {(e["row"]["receiver"], e["row"]["donor"]): e["row"] for e in q["full"]}
        seed = original.streams[p]["recovery"]
        cases[p] = q, original.generated[p], full, seed
        limit = q["base_ms"] + 300
        draws[p] = tuple(blocks.layout.pulse_counts(seed, math.ceil(limit / 1000)))
        check(draws[p] == fast._draw_counts(seed, limit) and draws[p][-1] < 100_000, p, "Pulse schedule")
    check(len(cases) == 69 and len(anchors) == 552, "original", "cohort")
    check(set(anchors) == {(*p, a, w) for p, a, w in product(cases, ARMS, ANCHORS)}, "original", "anchor grid")
    ordered = sorted(cases, key=lambda p: (-cases[p][0]["base_ms"], p))
    jobs = [(*p, a, w) for p, a, w in product(ordered, ARMS, ORDERS)]
    check(hashlib.sha256(fast._bytes(jobs)).hexdigest() == SCHEDULE, "fast/segments", "planned schedule")
    bounds = [blocks.reserve(cases[j[:2]][0]) for j in jobs]
    check(
        len(jobs) == 1656 and max(bounds) == MAXIMUM < fast.CAP and sum(bounds) == RESERVE, "fast/segments", "reserve"
    )
    params = dict(
        max_workers=8,
        plan_sha256=PLAN,
        parent_sha256=PARENT,
        qualification_sha256=QUALIFICATION,
        decisions_sha256=DECISIONS,
        cap=27_000_000,
        guide="source",
        h=8000,
        block_ms=2000,
        orders=list(ORDERS),
        max_steps=MAXIMUM,
        total_reserve=RESERVE,
    )
    return blocks.Reference(jobs, params, cases, anchors, draws, original.known)


def _state(ref):
    """Carry forward history fingerprints, resetting all work and outcome counts."""
    state = fast._Audit()
    state.known = ref.known.copy()
    state.eligible = {p: data[0] for p, data in ref.cases.items()}
    state.generated = {p: data[1] for p, data in ref.cases.items()}
    state.streams = {p: {"recovery": data[3]} for p, data in ref.cases.items()}
    return state


def _history_limit(row, changes, onset):
    """Last known unchanged frame, including a common start of a borrowed block."""
    first_changed = next((i for i, g in enumerate(row["block_donors"]) if g != row["receiver"] and changes[i]), 4)
    span = onset if first_changed == 0 else first_changed * 2000
    return min(row["handoff"]["frame"], row["b"] + span)


def _attempt(job, entry, ref, state, first, parts, anchors):
    p, arm = job[:2], job[2]
    q, arms, _, _ = ref.cases[p]
    prior = ref.anchors[*job[:3], "AABB"]["row"]
    fast._fields(entry, "job status wall_ms " + fast.CHECKS, job)
    expect(entry, job, job=list(job), status="completed")
    check(fast._int(entry["wall_ms"]), job, "job duration")
    r = entry["row"]
    fast._fields(r, fast.PLAY + " source_halves_sha256 anchors_sha256", job)
    fast._timing(r, job)
    check(r["cpu_us"] > 0 and r["wall_ms"] <= 5_400_000, job, "worker time")
    diff = first["between_tape_changes"]
    expect(
        r,
        job,
        **{k: prior[k] for k in blocks.COMMON},
        order=job[-1],
        source_halves_sha256=prior["source_blocks_sha256"],
        anchors_sha256=anchors,
        source_blocks_sha256=first["source_blocks_sha256"],
        between_tape_changes=diff,
    )
    blocks._ints(
        (
            r[k]
            for k in (
                "planned_borrowed_ticks",
                "planned_changed_ticks",
                "actual_borrowed_ticks",
                "actual_changed_ticks",
            )
        ),
        job,
    )
    # The absolute order never contains the legacy 'O'. Check the full
    # unchanged prefix explicitly for each new code, on successes and exits.
    frame = state._handoff(job, r)
    hand = r["handoff"]
    blocks._exposure(job, r, diff, parts, state.known)
    cutoff = _history_limit(r, diff, state.known["window onset", *p])
    saved = arms[arm]["verification"]["candidate_crossings"]
    check(hand["checkpoint"] >= bisect_right(saved, cutoff), job, "lost checkpoint on unchanged prefix")
    if not r["actual_changed_ticks"]:
        expect(
            hand,
            job,
            frame=q["b"] + 8000,
            early=False,
            finished_during_playback=False,
            checkpoint=bisect_right(saved, frame),
        )
    for donor, digest in r["pure_history_sha256"].items():
        state._remember(("pure history", r["prefix_sha256"], r["windows_sha256"][donor], frame - r["b"]), digest, job)
    if frame == q["b"] + 8000:
        state._remember(("pure history", r["prefix_sha256"], r["lock_sha256"], 8000), hand["input_sha256"], job)
    guide = q["geometry"]["cut"][arm]["matches_source"] and r["lock_matches_guide"]
    expect(r, job, prefix_through_handoff_matches_guide=guide if r["path"] else None)
    fast._search_path(r, job)
    checks = state._verified(job, entry, q["base_ms"] + 300, "segments")
    if checks:
        fresh = entry["verification"]
        check(fresh["wall_ms"] <= 300_000, job, "fresh check time")
        times = fresh["candidate_crossings"]
        expect(hand, job, checkpoint=bisect_right(times, frame))
        check([t for t in times if t <= cutoff] == [t for t in saved if t <= cutoff], job, "changed prior crossings")
        state.stats["late_crossings"] += len(fresh["strict_violations"])
    bound = blocks.reserve(q)
    check(r["ticks"] + checks <= state._budget(p, True) <= bound <= MAXIMUM, job, "step bound")
    state.stats.update(jobs=1)
    state.stats[blocks.old.stage(r)] += 1
    state.work.update(
        reserve=bound,
        ticks=r["ticks"],
        references=r["reference_ticks"],
        playback=frame,
        commits=r["end_frame"] - frame,
        rollouts=sum(d["steps"] for d in r["path"]) - (r["end_frame"] - frame),
    )


def _audit(doc, ref):
    phase = "fast/segments"
    fast._fields(doc, "study manifest_sha256 parameters jobs completed", phase)
    expect(doc, phase, study=phase, completed=True, parameters=ref.parameters)
    check(fast._hash(doc["manifest_sha256"]), phase, "manifest digest")
    entries = blocks.layout.indexed(doc, ref.schedule)
    state = _state(ref)
    counts = Counter()
    for p, case in ref.cases.items():
        first = entries[*p, "standard", ORDERS[0]]["row"]
        parts, anchors = blocks._split(p, first, ref, state.known)
        diff = first["between_tape_changes"]
        n = len(set(map(tuple, parts.values())))
        check(n == 2 ** sum(d > 0 for d in diff), p, "distinct window count")
        counts[n] += 1
        families = {}
        for arm in ARMS:
            prefix = *p, arm
            cells = families[arm] = {w: ref.anchors[*prefix, w] for w in ANCHORS}
            for w in ORDERS:
                job = *prefix, w
                cells[w] = entries[job]
                _attempt(job, entries[job], ref, state, first, parts, anchors)
        profile = blocks._profile(p, case, diff, families)
        for arm, cells in families.items():
            blocks._history((*p, arm), cells, parts, profile, state.known, state.stats)
    stats, work = state.stats, state.work
    wins, ticks, replay = stats["segments_finishes"], work["ticks"], work["segments_verification"]
    stages = {s: stats[s] for s in blocks.old.STAGES}
    check(stats["jobs"] == 1656 == sum(stages.values()), phase, "stage coverage")
    check(stages["finish"] + stages["playback_finish"] == wins, phase, "finish count")
    check(work["verifier_calls"] == 2 * wins and work["reserve"] == RESERVE, phase, "verification and reserve")
    check(ticks == sum(work[k] for k in ("references", "playback", "commits", "rollouts")), phase, "work partition")
    return dict(
        jobs=stats["jobs"],
        finishes=wins,
        late_crossings=stats["late_crossings"],
        late_finishes=stats["segments_late_finishes"],
        charged=ticks + replay,
        replay=replay,
        ticks=ticks,
        reserve=work["reserve"],
        stages=stages,
        distinct_windows_per_pair=dict(sorted(counts.items())),
        same_window_pairs=stats["same_window_pairs"],
        same_stop_only_pairs=stats["same_stop_only_pairs"],
        manifest_sha256=doc["manifest_sha256"],
        plan_sha256=PLAN,
    )


def audit(doc, ref):
    """Check an in-memory ledger against a validated reference. Never simulate."""
    try:
        return _audit(doc, ref)
    except (KeyError, IndexError, TypeError, AttributeError, OverflowError) as exc:
        raise ValueError("malformed Fresh segment ledger") from exc


def verify(directory=DIRECTORY):
    """Read public ledgers, reject incomplete schedules and return new-job costs."""
    directory = Path(directory)
    ref = reference(directory)
    return audit(fast._read(directory / "segments/results.json"), ref)


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2, sort_keys=True))
