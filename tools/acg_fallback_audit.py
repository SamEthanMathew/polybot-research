"""Independently audit the recorded fallback decisions and work, without running the game."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import datetime
from functools import lru_cache
from itertools import product
from pathlib import Path

if __package__:
    from .acg_factorial_audit import pulse_counts
else:
    from acg_factorial_audit import pulse_counts

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = ROOT / "results/research/acg-exchange"
RESULT = ROOT / "results/research/acg-followup/fallback"
RAW = ROOT / "runs/research/acg-followup/fallback"
PLAN = ROOT / "docs/research/acg-followup/fallback/protocol.md"
PLAN_HASH = "48b952dff2ef96e15fe63e88a7c6b4330f60a423522c19ff129bd56afd1eb435"
SEALS = {
    "controls": "4f1d26c0b31b001ca35e3b0dab4b7401019eef18dc424ee96e8dfc9eaa719b9c",
    "empty": "ab4034167c667b7587cafb587de597d0b55842e92e09a6093d4a123a51cc0370",
}
HISTORY = {
    "release": "55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e",
    "deadline": "63de26651169842078356ff4277f86c0a26130caef3b4a79ac1d7aa2f56db905",
    "stops": "f85a9ac4e4931d467efbd415ae0910558f15ffa3853386aed6af2491c8ad3a51",
}
# Slowest imported laps in results/research/acg-audit/replay.json. No control data.
REFERENCE = {
    "desert-1": (25139, [10728, 13076, 17443]),
    "summer-5": (49763, [7623, 13235, 17382, 23225, 26441, 34245, 44414, 48186]),
    "summer-7": (31129, [8415, 15972, 22144, 26714]),
    "winter-3": (34378, [5795, 9975, 16412, 24264, 25896]),
    "winter-5": (18306, [8603, 12106]),
}
FIELDS = ("track", "seed", "worker", "receiver", "h", "mode")
ARMS = ("standard", "once")
FIXED = ("base_ms", "stream", "b", "draws", "prefix_sha256", "lock_sha256")
SAME = FIXED + ("prefix_ticks", "release")
CAP = 24_000_000
SLOTS = 129


def require(test, problem):
    if not test:
        raise ValueError(problem)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def valid_hash(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def public(items):
    obj = dict(items)
    require(len(obj) == len(items), "duplicate JSON key")
    forbidden = {"recording", "recordings", "controls", "keys", "trackData", "tape"}
    require(not forbidden.intersection(obj), "unexpected private field")
    return obj


def key(row):
    return tuple(row[k] for k in FIELDS)


def index(rows):
    keyed = {key(r): r for r in rows}
    require(len(keyed) == len(rows), "duplicate job")
    return keyed


def reserve(a, limit):
    return SLOTS * min(limit - a, 4000) + min(limit - a, 1000)


def bounds(row):
    start, limit = row["b"] + row["h"], row["base_ms"] + 300
    full = row["base_ms"] + start
    extra = 0
    for a in range(start, limit, 1000):
        full += reserve(a, limit)
        if a == row["end_frame"]:
            extra += min(limit - a, 1000)
        if a > row["end_frame"]:
            extra += reserve(a, limit)
    return full, extra if row["terminal"] == "no_candidate" else 0


@lru_cache(maxsize=128)
def draws(stream, limit):
    return pulse_counts(stream, math.ceil(limit / 1000))


def history():
    """Rebuild the two schedules independently and check the archive joins."""
    panels = {}
    for name, expected in HISTORY.items():
        path = ORIGINAL / f"{name}.json"
        require(digest(path) == expected, f"changed {name} ledger")
        data = json.loads(path.read_bytes())
        panels[name] = index([r for r in data["rows"] if r["h"] in (3000, 8000) and not r.get("control")])
    old, off, stops = (panels[n] for n in ("release", "deadline", "stops"))
    pairs = {j[:3] for j in old}
    require(Counter(k[0] for k in pairs) == dict(zip(REFERENCE, (30, 38, 24, 23, 7), strict=True)), "pair counts")
    cells = tuple(product(ARMS, (3000, 8000), ("own", "exchange")))
    require(set(old) == set(off) == {(*p, *c) for p in pairs for c in cells}, "historical grid")
    groups = defaultdict(list)
    empty, early = [], []
    for job, r in old.items():
        t, seed, worker, arm, h, mode = job
        nxt = off[job]
        require(r["base_ms"] == REFERENCE[t][0] and r["b"] in (1000, 2000), "starting tape")
        require(r["stream"] == 280_000_000 + 100_000 * list(REFERENCE).index(t) + 1000 * seed + worker, "wrong stream")
        donor = arm if mode == "own" else ARMS[1 - ARMS.index(arm)]
        require(r["lock_sha256"] == old[*job[:3], donor, h, "own"]["lock_sha256"], "donor playback")
        require(r["prefix_sha256"] == old[*job[:4], 3000, "own"]["prefix_sha256"], "receiver prefix")
        require(all(r[f] == nxt[f] for f in (*FIXED, "finish_ms", "verified", "input_sha256")), "no-cutoff match")
        require(nxt["terminal"] == ("finish" if r["terminal"] == "finish" else "limit"), "no-cutoff endpoint")
        if r["terminal"] == "no_candidate":
            empty.append(job)
        elif r["terminal"] == "deadline":
            early.append(job)
        else:
            groups[t, h, mode].append(job)
    controls = [min(group, key=lambda j: (j[1], j[2], ARMS.index(j[3]))) for group in groups.values()]
    require(len(controls) == 19 and ("winter-3", 8000, "exchange") not in groups, "eligible control strata")
    require(Counter(old[j]["terminal"] for j in controls) == {"finish": 13, "limit": 6}, "control endpoints")
    require(
        Counter(r["terminal"] for r in old.values()) == dict(finish=591, limit=98, no_candidate=281, deadline=6),
        "historical endpoints",
    )
    first = {j for j in empty if len(old[j]["path"]) == 1}
    require(len(first) == 140 and set(stops) == first.union(early), "historical stop grid")
    schedule = {
        name: sorted(jobs, key=lambda j: (-old[j]["ticks"], j))
        for name, jobs in (("controls", controls + early), ("empty", empty))
    }
    selected = [old[j] for phase in schedule.values() for j in phase]
    require(max(bounds(r)[0] for r in old.values()) == 23_094_334 < CAP, "capacity")
    require(sum(r["ticks"] for r in selected) == 858_468_795, "previous steps")
    require(
        tuple(map(sum, zip(*(bounds(r) for r in selected), strict=True))) == (4_200_982_552, 3_215_061_593),
        "schedule bounds",
    )
    return old, off, stops, schedule


def params(jobs, old):
    ceilings = [bounds(old[j]) for j in jobs]
    return dict(
        step_cap=CAP,
        max_workers=6,
        plan_sha256=PLAN_HASH,
        original_sha256=HISTORY["release"],
        stops_sha256=HISTORY["stops"],
        previous_ticks=sum(old[j]["ticks"] for j in jobs),
        max_ticks=sum(v[0] for v in ceilings),
        max_extra_ticks=sum(v[1] for v in ceilings),
    )


def private_check(phase, ledger, target):
    """Optional check in the sealed checkout. Never emit private payloads."""
    folder = RAW / phase
    manifest = folder / "manifest.json"
    seal = ledger["manifest_sha256"]
    require(digest(manifest) == seal, "private manifest digest")
    plan = json.loads(manifest.read_bytes())
    dispatch = json.loads((folder / "dispatch.json").read_bytes())
    require(plan["parameters"] == ledger["parameters"] and plan["study"] == ledger["study"], "manifest fields")
    require(plan["schedule"] == [e["job"] for e in ledger["jobs"]], "manifest schedule")
    require(
        dispatch["completed"] and dispatch["manifest_sha256"] == seal and dispatch["result_sha256"] == digest(target),
        "dispatch completion",
    )
    for file, expected in plan["files"].items():
        require(digest(Path(file)) == expected, "private input changed")
    for i, (status, entry) in enumerate(zip(dispatch["jobs"], ledger["jobs"], strict=True)):
        require(all(status[k] == entry[k] for k in ("job", "status", "wall_ms")), "dispatch record")
        path = folder / f"job-{i:04d}.json"
        require(digest(path) == status["private_sha256"], "private row digest")
        saved = json.loads(path.read_bytes())
        require(saved["manifest_sha256"] == seal and saved["job"] == entry["job"], "private job")
        data = saved["data"]
        require(("recording" in data["row"]) == (entry["row"]["finish_ms"] is not None), "recording presence")
        data["row"].pop("recording", None)
        require(
            data["row"] == entry["row"] and data["verification"] == entry["verification"], "public/private mismatch"
        )
    return min(datetime.fromisoformat(s["started"]) for s in dispatch["jobs"]), datetime.fromisoformat(
        dispatch["ended"]
    )


def entries(phase, jobs, old, local):
    target = RESULT / phase / "results.json"
    ledger = json.loads(target.read_bytes(), object_pairs_hook=public)
    require(ledger["completed"] is True and ledger["study"] == "fallback/" + phase, "incomplete or wrong phase")
    require(
        ledger["manifest_sha256"] == SEALS[phase] and ledger["parameters"] == params(jobs, old), "seal or parameters"
    )
    items = ledger["jobs"]
    require([tuple(e["job"]) for e in items] == jobs, "wrong, missing, duplicated or reordered jobs")
    require(all(e["status"] == "completed" and e["wall_ms"] >= 0 for e in items), "incomplete job")
    times = private_check(phase, ledger, target) if local else None
    return items, times


def verify_proof(item, crossings, reference):
    row, proof = item["row"], item["verification"]
    f = row["finish_ms"]
    success = row["terminal"] == "finish"
    require((f is not None) == success == (proof is not None), "missing or spurious verification")
    require(
        item["acquisition_verifier_calls"] == int(success)
        and item["acquisition_verification_replay_ticks"] == (f or 0),
        "acquisition checks",
    )
    if not success:
        require(row["input_sha256"] is row["verified"] is None, "failure marked verified")
        return
    require(
        valid_hash(row["input_sha256"]) and row["verified"] is proof["fresh_process_verified"] is True,
        "success evidence",
    )
    require(
        proof["verifier_calls"] == 1 and proof["verification_replay_ticks"] == row["base_ms"] + 2 * f,
        "fresh check cost",
    )
    require(proof["candidate_crossings"] == crossings and proof["reference_crossings"] == reference, "fresh crossings")
    require(len(crossings) == len(reference), "missing checkpoints")
    strict = [
        dict(checkpoint=i, frame=v, limit=reference[i] + 2000)
        for i, v in enumerate(crossings)
        if v > reference[i] + 2000
    ]
    require(proof["strict_violations"] == strict == [], "strict crossing violation requires inspection")


def check_crossings(item, reference, deadlines):
    r = item["row"]
    played, committed = r["playback_crossings"], r["committed_crossings"]
    start = r["prefix_ticks"]
    cp = r["playback_end_cp"]
    require(cp == len(played) and all(0 < t <= start for t in played), "playback crossings")
    require(
        all(v["cp"] == cp + i and start < v["frame"] <= r["end_frame"] for i, v in enumerate(committed)),
        "commitment crossings",
    )
    times = played + [v["frame"] for v in committed]
    require(times == sorted(times) and len(times) <= len(deadlines), "checkpoint order")
    # A late crossing can evade the guard only on the first expired tick.
    require(all(t <= deadlines[i] + 1 for i, t in enumerate(times)), "crossing beyond the polling boundary")
    missed = cp < len(deadlines) and start > deadlines[cp]
    require(missed == (r["terminal"] == "deadline") and (not missed or start == deadlines[cp] + 1), "playback cutoff")
    verify_proof(item, times, reference)
    return times


def check_slots(d, deadlines, c, e):
    """Slot 0 preserves an alignment offset. Edited slots restart alignment after c."""
    slots, a = d["slots"], d["a"]
    require([s["index"] for s in slots] == list(range(SLOTS)), "slot ordering")
    representatives, eligible, forecasts = set(), [], {}
    for i, s in enumerate(slots):
        cp, t, rep = s["cp"], s["frame"], s["representative"]
        require(d["cp_start"] <= cp < len(deadlines) and s["deadline"] == deadlines[cp], "slot checkpoint")
        require(a < t < e and t == s["deadline"] + 1 and t != c, "slot stop tick")
        require(0 <= rep <= i and slots[rep]["representative"] == rep, "action representative")
        representatives.add(rep)
        value = s["score_at_commitment"]
        require(slots[rep]["score_at_commitment"] == value, "equal actions with different short scores")
        require((value is not None) == (t > c), "ineligible short score")
        if value is not None:
            require(type(value) in (float, int) and math.isfinite(value) and value >= -4000, "invalid commitment score")
            eligible.append((value, i))
        # Before c the same complete action must also have the same exit. After c
        # the original aligned slot must be allowed to diverge from edited copies.
        kind = rep, i == 0 and t > c
        require(forecasts.setdefault(kind, (cp, t)) == (cp, t), "duplicate edited action diverges")
    require(d["distinct_planned_segments"] == len(representatives), "distinct planned actions")
    require(
        d["short_count"] == len(eligible) and d["short_index"] == min(eligible, default=(None, -1))[1],
        "short minimum or slot-order tie",
    )
    require(d["pool_steps"] == sum(s["frame"] - a for s in slots), "empty pool steps")
    return len({slots[i]["representative"] for _, i in eligible})


def check_pool(d, limit, deadlines, duration):
    a = d["a"]
    c, e = min(limit, a + 1000), min(limit, a + 4000)
    long, short = d["long_count"], d["short_count"]
    require(0 <= long <= short <= SLOTS, "score counts")
    for n, i in ((long, d["ordinary_index"]), (short, d["short_index"])):
        require(-1 <= i < SLOTS and (n > 0) == (i >= 0), "winner or finite count")
    require(d["index"] == (d["ordinary_index"] if long else d["short_index"]), "failure to preserve ordinary choice")
    require(d["steps"] == d["pool_steps"] + duration, "commitment cost")
    # Bound the work of each non-finite slot by the actual feasible timeout ticks.
    lower, upper = long * duration, long * (e - a)
    for n, lo, hi in ((SLOTS - short, a, c), (short - long, c, e)):
        if n:
            lengths = [v + 1 - a for v in deadlines[d["cp_start"] :] if lo < v + 1 < hi]
            require(lengths, "no possible deadline in the recorded interval")
            lower += n * min(lengths)
            upper += n * max(lengths)
    require(lower <= d["pool_steps"] <= upper, "candidate work incompatible with finite counts")
    if long:
        require(d["slots"] is d["distinct_planned_segments"] is None, "unexpected empty pool details")
        if c == e:
            require(long == short and d["ordinary_index"] == d["short_index"], "same endpoints disagree")
        return None
    return check_slots(d, deadlines, c, e)


def check_old_stop(r, old, stop):
    first = stop["initial"]
    require(stop["terminal"] == old["terminal"] and stop["b"] == r["b"] and stop["ticks"] == old["ticks"], "stop case")
    require(
        first["at"] == r["prefix_ticks"]
        and first["cp"] == r["playback_end_cp"]
        and first["cutoff"] == r["checkpoint_limits"][first["cp"]],
        "stop handoff",
    )
    if not old["path"]:
        require(not stop["stops"] and first["late"] and stop["draws"] == r["draws"], "early stop")
        return
    (event,) = stop["stops"]
    require(not first["late"] and event["late"] and event["n"] == SLOTS, "first stop evidence")
    require(stop["draws"] == r["path"][0]["draws"], "stop draw count")
    for s in r["path"][0]["slots"]:
        require(
            (s["frame"], s["cp"], s["deadline"]) == (event["at"], event["cp"], event["cutoff"]), "changed first stops"
        )


def check_job(item, old, stop):
    r, job = item["row"], tuple(item["job"])
    require(key(r) == job and r["control"] is False and r["policy"] == "fallback" and r["cap"] == CAP, "identity")
    require(all(r[k] == old[k] for k in SAME) and valid_hash(r["playback_end_state_sha256"]), "handoff")
    base, reference = REFERENCE[r["track"]]
    start, limit = r["b"] + r["h"], base + 300
    deadlines = [t + 2000 for t in reference]
    require(
        deadlines == r["checkpoint_limits"] and all((t + 1) % 1000 and t + 1 != limit for t in deadlines), "deadlines"
    )
    times = check_crossings(item, reference, deadlines)
    stream = draws(r["stream"], limit)
    require(r["draws"] == stream[start // 1000], "initial skipped draws")
    path, prior = r["path"], old["path"]
    require(len(path) >= len(prior), "missing original decisions")
    if old["terminal"] != "no_candidate":
        require(
            len(path) == len(prior) and all(r[k] == old[k] for k in old if k not in ("path", "wall_ms", "cpu_us")),
            "control outcome changed",
        )
    for i, p in enumerate(prior):
        d = path[i]
        require((p["index"], p["a"], p["draws"]) == (d["ordinary_index"], d["a"], d["draws"]), "ordinary path mismatch")
        require(p["steps"] == d["steps" if p["index"] >= 0 else "pool_steps"], "historical decision charge")
    if stop is not None:
        check_old_stop(r, old, stop)
    end, terminal = r["end_frame"], r["terminal"]
    require(terminal in {"finish", "limit", "no_candidate", "deadline"}, "unknown terminal")
    require((terminal == "deadline") == (not path) == (r["release"] is None), "empty path or early exit")
    frame = r["prefix_ticks"]
    ticks = base + frame
    distinct = {}
    for i, d in enumerate(path):
        a = d["a"]
        c = min(limit, a + 1000)
        require(a == frame == start + i * 1000 < limit and d["draws"] == stream[a // 1000 + 1], "time or draw sequence")
        require(ticks + reserve(a, limit) <= CAP, "budget reservation")
        cp = bisect_right(times, a)
        require(d["cp_start"] == cp and (cp == len(deadlines) or a <= deadlines[cp]), "starting checkpoint")
        last = i + 1 == len(path)
        require((d["index"] < 0) == (last and terminal == "no_candidate"), "terminal pool")
        if d["index"] >= 0:
            frame = end if last and terminal == "finish" else c
            require(a < frame <= c, "commitment length")
        n = check_pool(d, limit, deadlines, frame - a)
        if n is not None:
            distinct[i] = n
            if d["index"] >= 0:
                s = d["slots"][d["index"]]
                require(frame == c and bisect_right(times, c) <= s["cp"], "fallback inconsistent with committed prefix")
        ticks += d["steps"]
    require(
        frame == end and (terminal != "limit" or end == limit) and (terminal != "finish" or end == r["finish_ms"]),
        "end frame",
    )
    full, extra = bounds(old)
    require(old["ticks"] <= ticks == r["ticks"] <= min(full, old["ticks"] + extra), "net charged steps")
    if old["terminal"] == "no_candidate":
        original = len(prior) - 1
        require(min(distinct) == original, "wrong first intervention opportunity")
        incremental = (
            path[original]["steps"] - path[original]["pool_steps"] + sum(d["steps"] for d in path[original + 1 :])
        )
        require(ticks - old["ticks"] == incremental, "overlapping work")
    return times, distinct


def read_short():
    """Cross-check a separate public experiment when its complete ledger is available."""
    path = RESULT.parent / "short-panel/results.json"
    if not path.is_file():
        return None
    ledger = json.loads(path.read_bytes(), object_pairs_hook=public)
    require(ledger["completed"] is True and ledger["study"] == "short-panel", "short panel incomplete")
    require(
        ledger["manifest_sha256"] == "2b3def251d54e3642cf81cde6d9c1126c4dce19d806816741f53854a13dc16fe",
        "short study seal",
    )
    items = ledger["jobs"]
    require(len(items) == 976 and all(e["status"] == "completed" for e in items), "short study grid")
    legacy = index([e["row"] for e in items if e["row"]["cutoff"] == "legacy"])
    require(len(legacy) == 488, "short legacy count")
    return legacy


def short_match(row, short):
    """While the decisions coincide, short and long simulations share each proposed first second."""
    require(short["policy"] == "short" and all(row[k] == short[k] for k in (*SAME, "playback_end_cp")), "short handoff")
    checks = 0
    for d, p in zip(row["path"], short["path"], strict=False):
        require(
            (d["a"], d["draws"], d["short_index"], d["short_count"]) == (p["a"], p["draws"], p["index"], p["finite"]),
            "shared short decision",
        )
        if d["slots"]:
            c = min(d["a"] + 1000, row["base_ms"] + 300)
            cost = sum(min(c, s["frame"]) - d["a"] for s in d["slots"])
            require(p["steps"] == cost + (c - d["a"] if p["index"] >= 0 else 0), "short candidate replay steps")
            if p["index"] < 0:
                predicted = [{k: s[k] for k in ("index", "frame", "cp", "deadline")} for s in d["slots"]]
                require(short["final_pool"] == predicted, "short final stop evidence")
            checks += 1
        # Once a different action is selected, later pools can depend on different states.
        if d["index"] != p["index"]:
            return checks
    require(len(row["path"]) == len(short["path"]), "shared path ended at different lengths")
    require(
        all(row[k] == short[k] for k in ("committed_crossings", "terminal", "end_frame", "finish_ms", "input_sha256")),
        "same selected path diverges",
    )
    return checks


def observed(cp, times, limits):
    if cp >= len(times):
        return "unvisited"
    return "on_time" if times[cp] <= limits[cp] else "late"


def stats(old, r, times, distinct):
    i = len(old["path"]) - 1
    tail = r["path"][i:]
    decisions = [d for d in tail if d["index"] >= 0]
    stats = Counter(
        cases=1,
        obtained_action=bool(decisions),
        additional_actions=len(decisions),
        returned_to_long=any(d["long_count"] for d in tail),
        extra_ticks=r["ticks"] - old["ticks"],
        retained_ms=max(0, r["base_ms"] - (r["finish_ms"] or r["base_ms"])),
    )
    stats["terminal_" + r["terminal"]] += 1
    stats["improved"] = int(stats["retained_ms"] > 0)
    stats["first_planned_actions"] = tail[0]["distinct_planned_segments"]
    stats["first_eligible_actions"] = distinct[i]
    stats["first_eligible_slots"] = tail[0]["short_count"]
    for j, n in distinct.items():
        d = r["path"][j]
        stats["empty_pools"] += 1
        stats["planned_actions_across_pools"] += d["distinct_planned_segments"]
        stats["eligible_slots"] += d["short_count"]
        stats["eligible_actions_across_pools"] += n
        stats["multiple_predicted_checkpoints"] += len({s["cp"] for s in d["slots"]}) > 1
        if d["index"] < 0:
            continue
        stats["fallback_commitments"] += 1
        current = d["cp_start"]
        predicted = d["slots"][d["index"]]["cp"]
        for label, cp in (("initial", current), ("predicted", predicted)):
            status = observed(cp, times, r["checkpoint_limits"])
            stats[f"all_{label}_{status}"] += 1
            if j == i:
                stats[f"first_{label}_{status}"] += 1
    return stats


def performance(rows):
    reference = sum(r["base_ms"] for r in rows)
    playback = sum(r["prefix_ticks"] for r in rows)
    commitments = sum(r["end_frame"] - r["prefix_ticks"] for r in rows)
    search = sum(d["steps"] for r in rows for d in r["path"])
    ticks = sum(r["ticks"] for r in rows)
    require(ticks == reference + playback + search, "aggregate step charge")
    return dict(
        attempts=len(rows),
        finishes=sum(r["terminal"] == "finish" for r in rows),
        retained_ms=sum(max(0, r["base_ms"] - (r["finish_ms"] or r["base_ms"])) for r in rows),
        ticks=ticks,
        reference_ticks=reference,
        playback_ticks=playback,
        rollout_ticks=search - commitments,
        commitment_ticks=commitments,
        candidate_slots=SLOTS * sum(len(r["path"]) for r in rows),
    )


def verify(local=False):
    """Check both complete phase ledgers. Optional local mode also compares private seals and dispatches."""
    require(digest(PLAN) == PLAN_HASH, "changed plan")
    old, off, stops, schedule = history()
    short = read_short()
    if short is not None:
        require(set(short) == {j for j in old if j[4] == 8000}, "short comparator IDs")
    combined, actual = dict(old), []
    phase_times = {}
    groups, checks = defaultdict(Counter), Counter()
    shared = {}
    transitions = Counter(both=0, short_only=0, fallback_only=0, neither=0)
    for phase, jobs in schedule.items():
        items, phase_times[phase] = entries(phase, jobs, old, local)
        for item in items:
            job, r = tuple(item["job"]), item["row"]
            prior = old[job]
            times, distinct = check_job(item, prior, stops.get(job))
            combined[job] = r
            actual.append(r)
            checks["late_playback_crossings"] += sum(
                t > r["checkpoint_limits"][i] for i, t in enumerate(r["playback_crossings"])
            )
            checks["late_committed_crossings"] += sum(
                v["frame"] > r["checkpoint_limits"][v["cp"]] for v in r["committed_crossings"]
            )
            if item["verification"]:
                checks["verifier_calls"] += 2
                checks["verification_replay_ticks"] += r["base_ms"] + 3 * r["finish_ms"]
            # Identical fixed playback at the shorter duration must have the same crossing history.
            if job[4] == 8000 and (*job[:4], 3000, job[5]) in shared:
                prev = shared[*job[:4], 3000, job[5]]
                require(
                    [t for t in r["playback_crossings"] if t <= prev["prefix_ticks"]] == prev["playback_crossings"],
                    "nested playback crossings",
                )
            if job[4] == 3000 and (*job[:4], 8000, job[5]) in shared:
                longer = shared[*job[:4], 8000, job[5]]
                require(
                    [t for t in longer["playback_crossings"] if t <= r["prefix_ticks"]] == r["playback_crossings"],
                    "nested playback crossings",
                )
            shared[job] = r
            if short is not None and job[4] == 8000:
                checks["empty_pools_checked_against_short"] += short_match(r, short[job])
                if phase == "empty" and len(prior["path"]) == 1:
                    checks["first_empty_short_checks"] += 1
                    checks["first_empty_short_finished"] += short[job]["terminal"] == "finish"
                    outcomes = short[job]["terminal"] == "finish", r["terminal"] == "finish"
                    transitions[
                        {
                            (True, True): "both",
                            (True, False): "short_only",
                            (False, True): "fallback_only",
                            (False, False): "neither",
                        }[outcomes]
                    ] += 1
            if phase == "empty":
                stage = "later"
                if len(prior["path"]) == 1:
                    stage = (
                        "within_action" if stops[job]["stops"][0]["at"] < prior["end_frame"] + 1000 else "prediction"
                    )
                findings = stats(prior, r, times, distinct)
                for name in ("all", stage, job[0], job[3], f"{job[5]}_{job[4]}"):
                    groups[name].update(findings)
                if stage != "later":
                    groups["first"].update(findings)
    if local:
        require(phase_times["controls"][1] <= phase_times["empty"][0], "dispatch preceded control completion")
    require(
        (groups["within_action"]["cases"], groups["prediction"]["cases"], groups["later"]["cases"]) == (40, 100, 141),
        "wrong stage denominators",
    )
    require(
        (
            groups["within_action"]["obtained_action"],
            groups["prediction"]["obtained_action"],
            groups["later"]["obtained_action"],
        )
        == (0, 100, 141),
        "first new actions inconsistent with historical stops",
    )
    if short is not None:
        require(checks["first_empty_short_checks"] == 140, "incomplete first-pool match")
    panels = {}
    for name, rows in (("ordinary", old), ("no_cutoff", off), ("fallback", combined)):
        panels[name] = {"total": performance(list(rows.values()))}
        for mode, h in product(("own", "exchange"), (3000, 8000)):
            cell = [r for j, r in rows.items() if j[4:] == (h, mode)]
            require(len(cell) == 244, "wrong combined denominator")
            panels[name][f"{mode}_{h}"] = performance(cell)
    require(
        panels["fallback"]["total"]["ticks"] - panels["ordinary"]["total"]["ticks"] == groups["all"]["extra_ticks"],
        "combined extra work",
    )
    require(panels["fallback"]["total"]["finishes"] == 591 + groups["all"]["terminal_finish"], "combined successes")
    require(len(actual) == 306 and len(combined) - len(actual) == 670, "actual versus carried records")
    fields = set(groups["all"]) | {"terminal_finish", "terminal_limit", "terminal_no_candidate"}
    fields.update(
        f"{w}_{c}_{v}"
        for w, c, v in product(("first", "all"), ("initial", "predicted"), ("on_time", "late", "unvisited"))
    )
    groups = {name: {k: int(v[k]) for k in sorted(fields)} for name, v in groups.items()}
    return dict(
        actual=performance(actual),
        carried_forward=670,
        checks=dict(checks),
        short_checked=short is not None,
        first_short_transitions=dict(transitions) if short is not None else None,
        original_empty_groups=groups,
        policies=panels,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="also check sealed local inputs and dispatch ledgers")
    try:
        print(json.dumps(verify(parser.parse_args().local), indent=2, sort_keys=True))
    except (FileNotFoundError, ValueError, KeyError, TypeError, IndexError) as exc:
        raise SystemExit(f"Fallback audit incomplete or failed — {exc}") from exc
