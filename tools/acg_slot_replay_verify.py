"""Check the independent replays from the numerical archive using Python only.

The optional local mode also opens the sealed manifests, dispatch and private
slot diagnostics in the original checkout. No simulator or acquisition imports.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from collections import Counter
from datetime import datetime
from functools import lru_cache
from pathlib import Path

if __package__:
    from . import acg_slot_replay_plan as plan
    from .acg_factorial_audit import pulse_counts
else:
    import acg_slot_replay_plan as plan
    from acg_factorial_audit import pulse_counts

read, require, digest = plan.read, plan.require, plan.digest
PRIVATE = plan.ROOT / "runs/research/acg-followup/slot-replay"
FIRST = "first-recheck"
SEAL = {
    "first": "42a6b22b1773e1fe00705d4f00de8ddd82f357ccbef51bdd36dfb7912b7b543d",
    FIRST: "54234eb821b2f4e94dfd29ff602b6f366dac1bfa980369515688c4e49de49788",
    "short": "eecb814c542db0539d37db513ae0e0ebdf1ce2782569a676bd8b62b9239576a0",
}
PANEL_SHA = "f177a01dfe0333004328179a68500f1904728cfb55e23f33afbf6a314c51c091"
RESULT = {
    FIRST: "bb627c794bb7980064f1506ac2432ccff15858149d71f3b3dcae15aa883df781",
    "short": "f8418f3f598f58e80f393601e4af74e54764150e3a845a4c846164b7189b3e05",
}
PLAN_SHA = "07fe526e613220b58d2a8bb968d057a8febc312d09a579587eecc239102a686c"
RESTART_SHA = "2d7285743cd6baa1651682d1f315cf357341dad8bf1e931f1071fd2d33c9c312"
INTERRUPTION_SHA = "77c3a97529ad3e9b8cd75d135b12b00f1994963345af83000cfe018e30252720"
REFERENCE = {
    "desert-1": (25139, [10728, 13076, 17443]),
    "summer-5": (49763, [7623, 13235, 17382, 23225, 26441, 34245, 44414, 48186]),
    "summer-7": (31129, [8415, 15972, 22144, 26714]),
    "winter-3": (34378, [5795, 9975, 16412, 24264, 25896]),
    "winter-5": (18306, [8603, 12106]),
}


def sha(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


@lru_cache(maxsize=160)
def draws(stream, decisions):
    return pulse_counts(stream, decisions)


def parameters(phase):
    _, next_jobs, _, _ = plan.schedules()
    p = dict(
        max_workers=1,
        timeout_seconds=3600,
        minimum_niceness=8,
        budget=plan.MAXIMUM,
        historical=plan.HISTORICAL,
        plan_sha256=PLAN_SHA,
    )
    if phase == FIRST:
        p["next_schedule"] = [list(j) for j in next_jobs]
        p.update(
            first_manifest=SEAL["first"],
            restart_sha256=RESTART_SHA,
            interrupted_dispatch=INTERRUPTION_SHA,
            initial_control_ticks=1_709_158,
            incomplete_bound=1_712_139,
            diagnostic_ticks=1_696_448,
            diagnostic_padding=126,
        )
    else:
        p["first_manifest"] = SEAL[FIRST]
        p["restart_sha256"] = RESTART_SHA
        p["short_sha256"] = digest(plan.PANEL)
    return p


def private_data(phase, schedule, progress):
    folder = PRIVATE / phase
    manifest = folder / "manifest.json"
    require(digest(manifest) == SEAL[phase], "private manifest hash")
    m, d = read(manifest), read(folder / "dispatch.json")
    require(m["study"] == "slot-replay/" + phase and m["parameters"] == parameters(phase), "plan mismatch")
    require(m["schedule"] == [list(j) for j in schedule] == [e["job"] for e in d["jobs"]], "wrong schedule")
    require(d["manifest_sha256"] == SEAL[phase], "dispatch uses different seal")
    for file, expected in m["files"].items():
        require(digest(Path(file)) == expected, "changed private input")
    if not progress:
        require(
            d["completed"] and d["result_sha256"] == digest(plan.PUBLIC / phase / "results.json"),
            "public and private ledgers disagree",
        )
    data = []
    previous = None
    for i, status in enumerate(d["jobs"]):
        if progress and status["status"] in ("pending", "running"):
            continue
        require(status["status"] == "completed" and len(data) == i, "incomplete or skipped job")
        path = folder / f"job-{i:04d}.json"
        require(digest(path) == status["private_sha256"], "private result hash")
        saved = read(path)
        require(saved["job"] == status["job"] and saved["manifest_sha256"] == SEAL[phase], "private job mismatch")
        start, end = map(datetime.fromisoformat, (status["started"], status["ended"]))
        require(previous is None or previous <= start, "job overlap")
        require(start <= end and 0 < status["wall_ms"] <= ((end - start).total_seconds() + 1) * 1000, "invalid timing")
        previous = end
        data.append((saved["data"], status["wall_ms"]))
    return data


def public_data(phase, schedule):
    path = plan.PUBLIC / phase / "results.json"
    require(digest(path) == RESULT[phase], "different completed replay ledger")
    package = read(path)
    require(package["study"] == "slot-replay/" + phase and package["completed"], "incomplete numerical ledger")
    require(
        package["manifest_sha256"] == SEAL[phase] and package["parameters"] == parameters(phase),
        "different input manifest or parameters",
    )
    rows = package["jobs"]
    require([tuple(r["job"]) for r in rows] == schedule, "missing or extra job")
    require(all(e["status"] == "completed" for e in rows), "incomplete public row")
    return rows


def common(job, data, history, elapsed):
    info, start = data["info"], data["start"]
    t, ref = REFERENCE[job[0]]
    stream = 280000000 + 100000 * plan.TRACKS.index(job[0]) + 1000 * job[1] + job[2]
    require(info["base_ms"] == t and info["reference_crossings"] == ref, "wrong reference")
    require(info["stream"] == stream and info["stop"] == 8000 + info["b"], "wrong release schedule")
    require(
        all(info[k] == history[k] for k in ("b", "stream", "base_ms", "prefix_sha256", "lock_sha256", "draws")),
        "different input digests, seed, playback length or draws",
    )
    require(start["release"] == history["release"] and sha(start["body_sha256"]), "different release measurement")
    instant = start["initial"]
    require(history["prefix_ticks"] == instant["at"] <= info["stop"], "actual playback duration")
    require(len(start["crossings"]) == instant["cp"] <= len(ref), "wrong pending checkpoint")
    check_crossings(start["crossings"], 0, 0, instant["at"], ref)
    validate_instant(instant, ref)
    require(type(data["cpu_us"]) is int and data["cpu_us"] > 0 and 0 < data["wall_ms"] <= elapsed, "invalid clocks")
    return info["stop"], ref


def validate_instant(s, ref):
    require(0 <= s["cp"] <= len(ref), "bad checkpoint")
    deadline = None if s["cp"] == len(ref) else ref[s["cp"]] + 2000
    require(
        s["cutoff"] == deadline and s["late"] == (deadline is not None and s["at"] > deadline),
        "wrong deadline or expiry label",
    )


def check_crossings(events, cp, before, end, ref):
    late = 0
    for event in events:
        require(cp == event["cp"] < len(ref) and before < event["frame"] <= end, "impossible crossing")
        late += event["frame"] > ref[cp] + 2000
        before = event["frame"] - 1
        cp += 1
    return late


def slot_counts(slots):
    bins = Counter((s["at"], s["cp"], s["cutoff"], s["late"], s["finish"], s["score"] is not None) for s in slots)
    return [dict(at=t, cp=c, cutoff=d, late=late, finish=f, finite=q, n=n) for (t, c, d, late, f, q), n in bins.items()]


def check_bucket(pool):
    n, f = pool["slots"], pool["finite"]
    require(n == 129 and 0 <= f <= n and -1 <= pool["winner"] < n, "slot count or choice")
    require((pool["winner"] == -1) == (f == 0), "winner status")
    require(int(f > 0) <= pool["tied_minima"] <= f and sha(pool["pool_sha256"]), "minimum count or digest")
    require(1 <= pool["template_ticks"] <= 1000, "unedited proposal length")
    for k in ("planned", "executed"):
        count, same = pool[k + "_count"], pool["unchanged_" + k]
        require(1 <= count <= n and 0 <= same <= n - count, "inconsistent number of distinct proposals")
    require(0 <= pool["tail_only"] <= pool["unchanged_executed"], "impossible tail count")
    require(pool["endpoint_expiries"] == 0, "unexpected endpoint expiry on selected tracks")


def check_private_pool(slots, pool, start, action_end, end, ref, cp, guard=True):
    require([s["index"] for s in slots] == list(range(129)), "missing or duplicate slot")
    for s in slots:
        validate_instant(s, ref)
        check_crossings(s["crossings"], cp, start, s["at"], ref)
        require(s["cp"] == cp + len(s["crossings"]), "pending checkpoint changed without crossing")
        require(start < s["at"] <= end and s["used"] == min(s["at"], action_end) - start, "slot duration")
        require(
            s["endpoint_expiry"] == (guard and not s["finish"] and s["late"] and s["at"] == end),
            "incorrect expiry at endpoint",
        )
        require(all(sha(s[k]) for k in ("body_sha256", "segment_sha256", "executed_sha256")), "invalid slot digest")
        if s["score"] is None:
            require(guard and s["late"] and s["at"] == s["cutoff"] + 1 < end and not s["finish"], "invalid rejection")
        else:
            require(math.isfinite(s["score"]) and (s["finish"] or s["at"] == end), "invalid finite score")
    valid = sorted((s["score"], s["index"]) for s in slots if s["score"] is not None)
    require(
        len(valid) == pool["finite"] and pool["winner"] == (valid[0][1] if valid else -1),
        "selected action disagrees with private score ordering",
    )
    require(pool["tied_minima"] == sum(v == valid[0][0] for v, _ in valid), "wrong minimum tie count")
    require(pool["template_ticks"] == slots[0]["used"], "template length")
    for part, field in (("planned", "segment_sha256"), ("executed", "executed_sha256")):
        require(pool[part + "_count"] == len({v[field] for v in slots}), "different distinct count")
        require(pool["unchanged_" + part] == sum(v[field] == slots[0][field] for v in slots[1:]), "baseline count")
    only = sum(
        s["segment_sha256"] != slots[0]["segment_sha256"] and s["executed_sha256"] == slots[0]["executed_sha256"]
        for s in slots[1:]
    )
    require(only == pool["tail_only"], "different tail-only count")


def first_record(job, row, bins, old, prior, elapsed, private):
    h, ref = common(job, row, old, elapsed)
    label, pool = job[-1], row["pool"]
    t = old["base_ms"]
    initial = row["start"]["initial"]
    instant = initial["at"]
    state = row["state_check"]
    require(state["repeated"] == {"early": 0, "positive": 129, "miss": 128}[label], "handoff repetitions")
    require(0 <= state["different_padding"] <= state["repeated"] and sha(state["payload_sha256"]), "state counts")
    require(label == "early" if initial["late"] else label != "early", "wrong handoff status")
    require(row["prefix_steps"] == (instant if label == "early" else 129 * h), "fresh prefix work")
    count = 0 if label == "early" else 129
    require(sum(s["n"] for s in bins) == count and all(s["n"] > 0 for s in bins), "incomplete stop bins")
    for event in bins:
        validate_instant(event, ref)
        require(h < event["at"] <= h + 4000, "stopped outside first scoring horizon")
        require(event["finite"] == (event["finish"] or event["at"] == h + 4000), "wrong score status")
        if not event["finite"]:
            require(event["late"] and event["at"] == event["cutoff"] + 1, "wrong early rejection")
    forecast = sum((s["at"] - h) * s["n"] for s in bins)
    commit = 1000 if label == "positive" else 0
    require(
        forecast == row["rollout_steps"] and forecast + commit == row["original_first_charge"],
        "wrong forecast or commitment charge",
    )
    require(row["direct_steps"] == (h + commit if commit else 0), "wrong positive control replay")
    require(
        row["ticks"] == t + row["prefix_steps"] + forecast + row["direct_steps"] <= plan.bound(old, label),
        "wrong first-phase work",
    )
    n = h // 1000 + bool(count)
    random = draws(old["stream"], n)
    require(old["draws"] == random[h // 1000] and row["final_draws"] == random[n], "random draws changed")
    if prior:
        require(
            prior["initial"] == initial and prior["draws"] == row["final_draws"] and prior["ticks"] == old["ticks"],
            "archived charge, stop or draws differ",
        )
    if label == "early":
        require(
            pool is None and instant == initial["cutoff"] + 1 < h and row["ticks"] == old["ticks"],
            "incorrect early exit",
        )
        return
    check_bucket(pool)
    require(
        old["path"][0] == dict(a=h, index=pool["winner"], draws=random[n], steps=forecast + commit),
        "changed selected index, draws or charge",
    )
    require(pool["finite"] == sum(s["n"] for s in bins if s["finite"]), "finite count differs from endpoint bins")
    if private:
        check_private_pool(private["slots"], pool, h, h + 1000, h + 4000, ref, initial["cp"])
    if label == "positive":
        require(pool["winner"] >= 0, "no accepted control candidate")
        return
    (expired,) = prior["stops"]
    require(bins == [dict(expired, finish=False, finite=False)], "different stop frame, reason or checkpoint")
    delta = expired["at"] - h
    require(0 < delta < 4000 and expired["cp"] == initial["cp"], "wrong threatened checkpoint")
    require(row["ticks"] == prior["ticks"] + 128 * h and forecast == 129 * delta, "fresh replay charge identity")
    require(pool["finite"] == 0 and pool["template_ticks"] == min(delta, 1000), "wrong unedited extent")
    require(
        pool["executed_count"] <= pool["planned_count"]
        and pool["tail_only"] == pool["unchanged_executed"] - pool["unchanged_planned"],
        "invalid effective count",
    )
    if delta >= 1000:
        require(pool["executed_count"] == pool["planned_count"] and not pool["tail_only"], "spurious tail")


def technical_history(private, jobs):
    first, diagnostic = PRIVATE / "first", PRIVATE / "diagnostic"
    require(
        digest(first / "manifest.json") == SEAL["first"] and digest(first / "dispatch.json") == INTERRUPTION_SHA,
        "initial interruption changed",
    )
    original = read(first / "dispatch.json")
    require([tuple(j["job"]) for j in original["jobs"]] == jobs, "repetition changed schedule")
    require(
        [j["status"] for j in original["jobs"]] == ["completed", "technical_error"] + ["pending"] * 154,
        "wrong initial status",
    )
    require(digest(first / "job-0000.json") == original["jobs"][0]["private_sha256"], "initial control hash")
    initial = read(first / "job-0000.json")["data"]
    if private:
        require(
            all(private[0][0][k] == value for k, value in initial.items() if k not in ("wall_ms", "cpu_us")),
            "original completed control did not reproduce",
        )
    failure = read(first / "error-0001.json")
    require(failure["returncode"] == 1 and "body_sha256" in failure["stderr"], "different original discrepancy")
    diag_plan, diag = read(diagnostic / "manifest.json"), read(diagnostic / "result.json")["data"]
    require(all(digest(Path(f)) == checksum for f, checksum in diag_plan["files"].items()), "diagnostic input changed")
    require(tuple(diag_plan["job"]) == jobs[1] and diag_plan["first"] == SEAL["first"], "wrong diagnostic input")
    require(
        diag["length"] == 227 and diag["ends"] == [208] and diag["ticks"] == 1_696_448 <= diag_plan["cap"],
        "different diagnostic length or charge",
    )
    require(len({r["i"] for r in diag["changes"]}) == len(diag["changes"]) == 126, "diagnostic count changed")
    for change in diag["changes"]:
        require(
            change["decoded_equal"]
            and 0 < change["i"] < 129
            and change["offsets"]
            and all(208 <= offset < 227 for offset in change["offsets"]),
            "difference lies inside decoded fields",
        )


def diversity(group):
    pools = [r["pool"] for r in group]
    require(pools, "empty diagnostic stratum")
    counts = {
        field: sum(p[field] for p in pools)
        for field in ("planned_count", "executed_count", "unchanged_planned", "unchanged_executed", "tail_only")
    }
    return dict(
        pools=len(pools),
        slots=len(pools) * 129,
        **counts,
        min_executed=min(p["executed_count"] for p in pools),
        max_executed=max(p["executed_count"] for p in pools),
        effective_losses=counts["planned_count"] - counts["executed_count"],
        pools_with_losses=sum(p["executed_count"] < p["planned_count"] for p in pools),
        with_tail_changes=sum(p["tail_only"] > 0 for p in pools),
        work=sum(r["ticks"] for r in group),
    )


def verify_first(*, local=False, progress=False):
    phase1, _, history, stops = plan.schedules()
    require(
        digest(plan.PLAN) == PLAN_SHA and digest(plan.PLAN.with_name("restart.md")) == RESTART_SHA, "study plan changed"
    )
    raw = private_data(FIRST, phase1, progress) if local or progress else None
    if raw is not None:
        technical_history(raw, phase1)
    if progress:
        entries = [
            dict(
                job=j, row={k: v for k, v in d.items() if k != "slots"}, stop_bins=slot_counts(d["slots"]), wall_ms=wall
            )
            for j, (d, wall) in zip(phase1[: len(raw)], raw, strict=True)
        ]
    else:
        entries = public_data(FIRST, phase1)
    groups = {"positive": [], "early": [], "miss": []}
    for i, entry in enumerate(entries):
        job, row = tuple(entry["job"]), entry["row"]
        private = None
        if raw is not None:
            private, wall = raw[i]
            require(
                wall == entry["wall_ms"]
                and row == {k: v for k, v in private.items() if k != "slots"}
                and slot_counts(private["slots"]) == entry["stop_bins"],
                "incorrect reduction",
            )
        first_record(job, row, entry["stop_bins"], history[job[:6]], stops.get(job[:6]), entry["wall_ms"], private)
        groups[job[-1]].append(row)
    if progress:
        return dict(checked=len(entries), scheduled=len(phase1))
    before = [r for r in groups["miss"] if r["pool"]["template_ticks"] < 1000]
    later = [r for r in groups["miss"] if r["pool"]["template_ticks"] == 1000]
    require([len(before), len(later)] == [40, 100], "unexpected truncated template count")
    offsets = Counter(
        s["at"] - e["row"]["info"]["stop"] for e in entries if e["job"][-1] == "miss" for s in e["stop_bins"]
    )
    require(offsets == {624: 40, 1416: 11, 1604: 10, 2729: 4, 2976: 41, 3729: 34}, "changed timeout offset")
    by_offset = {
        str(delta): diversity([r for r in groups["miss"] if r["rollout_steps"] == 129 * delta])
        for delta in sorted(offsets)
    }
    require(sum(d["pools"] for d in by_offset.values()) == 140, "missing expiry group")
    positive = [r["pool"] for r in groups["positive"]]
    work = {k: sum(r["ticks"] for r in rows) for k, rows in groups.items()}
    require(all(v <= plan.MAXIMUM[k] for k, v in work.items()), "phase one charge bound")
    return dict(
        jobs=len(entries),
        original_misses=diversity(groups["miss"]),
        proposal=diversity(before),
        forecast=diversity(later),
        by_offset=by_offset,
        accepted_controls=len(groups["positive"]),
        control_baseline_wins=sum(p["winner"] == 0 for p in positive),
        control_ties=sum(p["tied_minima"] > 1 for p in positive),
        control_finite_slots=sum(p["finite"] for p in positive),
        control_slots=len(groups["positive"]) * 129,
        early_exits=len(groups["early"]),
        offsets_ms={str(t): n for t, n in sorted(offsets.items())},
        checks=sum(e["row"]["state_check"]["repeated"] for e in entries),
        different_padding=sum(e["row"]["state_check"]["different_padding"] for e in entries),
        by_class=work,
        ticks=sum(work.values()),
        cpu_us=sum(e["row"]["cpu_us"] for e in entries),
        internal_ms=sum(e["row"]["wall_ms"] for e in entries),
        elapsed_ms=sum(e["wall_ms"] for e in entries),
        additional_measured_ticks=1_709_158 + 1_696_448,
        incomplete_attempt_upper=1_712_139,
        combined_bound=550_835_527,
    )


def empty_digest(events):
    if events is None:
        return None
    ordered = json.dumps(events, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(ordered.encode()).hexdigest()


def short_record(job, row, recorded, elapsed, private):
    h, ref = common(job, row, recorded, elapsed)
    t, limit = recorded["base_ms"], recorded["base_ms"] + 300
    cp = row["start"]["initial"]["cp"]
    frame = recorded["prefix_ticks"]
    require(
        cp == recorded["playback_end_cp"] and job == plan.key(recorded) + (recorded["cutoff"],),
        "short comparison on different checkpoint or job",
    )
    comparisons = (
        "path",
        "terminal",
        "end_frame",
        "finish_ms",
        "input_sha256",
        "committed_crossings",
        "playback_end_state_sha256",
    )
    require(all(row[k] == recorded[k] for k in comparisons), "recorded decision or outcome differs")
    require(row["empty_pool_sha256"] == empty_digest(recorded["final_pool"]), "different empty-pool stops")
    require(sha(row["release_payload_sha256"]) and sha(row["final_payload_sha256"]), "bad exposed record digest")
    guard = job[-1] == "legacy"
    path = row["path"]
    crossings = row["committed_crossings"]
    check_crossings(crossings, cp, frame, row["end_frame"], ref)
    require((not path) == (guard and row["start"]["initial"]["late"]), "unexpected pre-handoff stop")
    require(frame == h if path else frame < h, "wrong playback endpoint")
    stream = row["info"]["stream"]
    counts = draws(stream, h // 1000 + len(path))
    require(counts[h // 1000] == row["info"]["draws"], "wrong skipped randomness")
    search_ticks, before_commit, seen = t + frame, 0, 0
    if private is not None:
        require(len(private["vectors"]) == len(path), "number of private score vectors")
    last = len(path) - 1
    for i, (step, pool) in enumerate(zip(path, row["pools"], strict=True)):
        check_bucket(pool)
        require(step["a"] == frame and counts[frame // 1000 + 1] == step["draws"], "stream or frame mismatch")
        require(step["index"] == pool["winner"] and step["finite"] == pool["finite"], "different ordering")
        require(
            step["expired_at_horizon"] == step["finite_expired"] == pool["endpoint_expiries"], "horizon boundary count"
        )
        require(guard or step["finite"] == 129, "cutoff-free rejection")
        end = min(limit, frame + 1000)
        require(frame < end and t + 300 >= end, "invalid scoring horizon")
        chosen = step["index"]
        if chosen < 0:
            require(i == last and row["terminal"] == "no_candidate", "incorrect empty-pool classification")
            next_frame = frame
        else:
            next_frame = row["end_frame"] if i == last else end
            require(frame < next_frame <= end, "selected action duration")
        before_commit = step["steps"] - (next_frame - frame)
        require(129 <= before_commit <= 129 * (end - frame), "wrong rollout work")
        events = [e for e in crossings if frame < e["frame"] <= next_frame]
        if private is not None:
            slots = private["vectors"][i]
            check_private_pool(slots, pool, frame, end, end, ref, cp + seen, guard)
            require(sum(s["at"] - frame for s in slots) == before_commit, "wrong individual score costs")
            if chosen >= 0:
                require(
                    slots[chosen]["at"] == next_frame and events == slots[chosen]["crossings"],
                    "selected commitment differs from prediction",
                )
            else:
                require(
                    private["final_pool"]
                    == [dict(index=s["index"], frame=s["at"], cp=s["cp"], deadline=s["cutoff"]) for s in slots],
                    "empty-pool details differ",
                )
        seen += len(events)
        search_ticks += step["steps"]
        frame = next_frame
    require(seen == len(crossings) and frame == row["end_frame"], "unaccounted crossings or selected frame")
    require(search_ticks == row["search_ticks"] == recorded["ticks"], "short charge differs from archive")
    if row["terminal"] == "finish":
        require(frame == row["finish_ms"] and recorded["verified"] and sha(row["input_sha256"]), "finish digest")
    else:
        require(row["finish_ms"] is row["input_sha256"] is None, "unsuccessful finish data")
        require((row["terminal"] == "limit") == (frame == limit), "wrong finish limit")
    require(
        row["selected"]
        == dict(
            end_frame=frame,
            finish=row["terminal"] == "finish",
            body_sha256=row["final_payload_sha256"],
            crossings=len(crossings),
        ),
        "different selected sequence on direct replay",
    )
    fresh_work = 0
    if path:
        a = path[-1]["a"]
        fresh_work = 129 * a + before_commit
        require(
            row["fresh"]
            == dict(
                a=a, slots=129, winner=path[-1]["index"], pool_sha256=row["pools"][-1]["pool_sha256"], ticks=fresh_work
            ),
            "from-zero last decision, selection or charge differed",
        )
    else:
        require(row["fresh"] is None and row["terminal"] == "deadline", "early-exit final pool")
    require(row["ticks"] == search_ticks + frame + fresh_work <= plan.bound(recorded, "short"), "total replay charge")


def cutoff_comparison(history):
    """Compare all 488 paired assignments in the completed short panel.

    The all-empty-pool analysis is post hoc. It uses a different denominator
    from the two strata fixed by the original long-horizon first-pool stops.
    """
    _, _, old, stops = plan.schedules()
    require(len(history) == len(old) * 2 == 976, "incomplete cutoff comparison")
    totals = {"own": Counter(), "exchange": Counter(), "all": Counter()}
    groups = {"all": Counter(), "own": Counter(), "exchange": Counter()}
    strata = {"forecast": Counter(), "proposal": Counter()}
    leads, delays = [], []
    fixed = ("prefix_sha256", "lock_sha256", "draws", "stream", "base_ms", "b", "h", "receiver", "mode")
    for job, earlier in old.items():
        on, off = (history[job + (g,)] for g in ("legacy", "disabled"))
        mode = job[-1]
        require(all(on[k] == off[k] == earlier[k] for k in fixed), "different playbacks or random stream")
        require(plan.key(on) == plan.key(off) == job, "different short receiver")
        require((on["cutoff"], off["cutoff"]) == ("legacy", "disabled"), "different cutoff ordering")
        require(on["policy"] == off["policy"] == "short", "incorrect scoring rule")
        a, b = on["path"], off["path"]
        require(
            len(a) <= len(b) and all(s["index"] >= 0 and s["finite"] == 129 for s in b),
            "missing or rejected cutoff-free choice",
        )
        require(off["prefix_ticks"] == off["b"] + 8000, "disabled cutoff ended playback early")
        counts = Counter(
            assignments=1,
            shared_times=len(a),
            no_cutoff_only=len(b) - len(a),
            same_complete_path=int(a == b),
            early=int(not a),
        )
        if not a:
            require(
                on["terminal"] == "deadline"
                and off["terminal"] == "limit"
                and on["prefix_ticks"] == on["end_frame"] < off["prefix_ticks"],
                "wrong pre-handoff exit",
            )
        else:
            for field in ("prefix_ticks", "release", "playback_end_state_sha256", "playback_end_cp"):
                require(on[field] == off[field], "different handoff before a joint decision")
        chosen = [s for s in a if s["index"] >= 0]
        require(a[: len(chosen)] == chosen, "choice after an empty pool")
        require(all(s["finite"] == 129 for s in chosen), "partially rejected chosen pool")
        require(chosen == b[: len(chosen)], "jointly accepted decision changed")
        counts.update(
            joint_assignments=int(bool(chosen)),
            joint_choices=len(chosen),
            joint_baseline=sum(s["index"] == 0 for s in chosen),
            empty=int(len(a) > len(chosen)),
        )
        shared = [x for x in off["committed_crossings"] if x["frame"] <= on["end_frame"]]
        require(shared == on["committed_crossings"], "committed checkpoint prefix differs")
        counts["shared_crossings"] += len(shared)
        deadlines = [t + 2000 for t in REFERENCE[job[0]][1]]
        require(all(x["frame"] < deadlines[x["cp"]] for x in shared), "shared crossing reached deadline")
        counts["post_stop_crossings"] += len(off["committed_crossings"]) - len(shared)
        require(
            (on["finish_ms"], on["input_sha256"]) == (off["finish_ms"], off["input_sha256"]),
            "different verified finish or time",
        )
        if on["terminal"] == "finish":
            require(on["verified"] and off["verified"] and a == b, "unverified finish or changed path")
            counts["finished"] += 1
        elif on["terminal"] == "limit":
            require(a == b and off["terminal"] == "limit", "changed common limit")
            counts["common_limit"] += 1
        if on["terminal"] == "no_candidate":
            require(
                len(a) == len(chosen) + 1 and a[-1]["finite"] == 0 and a[-1]["index"] == -1, "terminal pool not empty"
            )
            missing, alternative = a[-1], b[len(a) - 1]
            require(
                missing["a"] == alternative["a"] == on["end_frame"] and missing["draws"] == alternative["draws"],
                "draws or start for opposed empty pool",
            )
            require(off["terminal"] == "limit" and off["end_frame"] == off["base_ms"] + 300, "other run recovered")
            cp = on["playback_end_cp"] + len(shared)
            deadline = deadlines[cp]
            expiry = deadline + 1
            lead = expiry - on["end_frame"]
            leads.append(lead)
            require(
                on["final_pool"] == [dict(index=i, frame=expiry, deadline=deadline, cp=cp) for i in range(129)],
                "any final slot differed in checkpoint, deadline or expiry",
            )
            require(1 < lead < 1000 and missing["steps"] == 129 * lead, "different empty-pool charge")
            further = off["committed_crossings"][len(shared) :]
            require(
                all(x["cp"] == cp + i and x["frame"] > deadlines[x["cp"]] for i, x in enumerate(further)),
                "unexpected on-time or nonsequential crossing",
            )
            if further:
                delays.append(further[0]["frame"] - deadline)
            tally = Counter(
                pools=1,
                crossed_later=int(bool(further)),
                unpassed_by_limit=int(not further),
                following_crossings=max(0, len(further) - 1),
            )
            groups[mode].update(tally)
            groups["all"].update(tally)
            if job in stops and stops[job]["stops"]:
                (previous,) = stops[job]["stops"]
                require(
                    (previous["cp"], previous["cutoff"], previous["at"]) == (cp, deadline, expiry),
                    "earlier long-horizon miss changed",
                )
                delta = expiry - stops[job]["initial"]["at"]
                m = len(chosen)
                require(
                    m == delta // 1000
                    and all(s["steps"] == 130000 for s in chosen)
                    and on["ticks"] - earlier["ticks"] == 1000 * m,
                    "postponement charge identity",
                )
                label = "forecast" if delta > 1000 else "proposal"
                strata[label].update(tally)
                strata[label].update(committed=m, long_ticks=earlier["ticks"], short_ticks=on["ticks"])
        else:
            require(len(chosen) == len(a) and on["final_pool"] is None, "unexpected pool data")
        totals[mode].update(counts)
        totals["all"].update(counts)
    expected = {
        "own": (244, 3299, 3116, 183, 3347, 388, 17),
        "exchange": (198, 1307, 1077, 230, 5339, 60, 1),
        "all": (442, 4606, 4193, 413, 8686, 448, 18),
    }
    for group, c in totals.items():
        require(
            (
                c["joint_assignments"],
                c["shared_times"],
                c["joint_choices"],
                c["empty"],
                c["no_cutoff_only"],
                c["shared_crossings"],
                c["finished"],
            )
            == expected[group],
            "different decision or crossing totals",
        )
        require(c["shared_times"] == c["joint_choices"] + c["empty"], "unclassified common decision")
    require(totals["all"]["same_complete_path"] == 69 and totals["all"]["early"] == 6, "unmatched prefix counts")
    require(
        groups["all"] == dict(pools=413, crossed_later=20, unpassed_by_limit=393, following_crossings=2),
        "incorrect number of later crossings",
    )
    require(
        groups["own"]["crossed_later"] == 5 and groups["exchange"]["crossed_later"] == 15, "incorrect crossing group"
    )
    require(
        (min(leads), max(leads), min(delays), max(delays)) == (77, 976, 101, 31138),
        "different expiry or crossing range",
    )
    for name, expected_counts in (("forecast", (100, 213, 7)), ("proposal", (40, 0, 1))):
        c = strata[name]
        require((c["pools"], c["committed"], c["crossed_later"]) == expected_counts, "wrong planned strata")
    return dict(
        shared={k: dict(v) for k, v in totals.items()},
        post_hoc_empty_pools={k: dict(v) for k, v in groups.items()},
        original_long_misses={k: dict(v) for k, v in strata.items()},
        post_hoc_expiry_lead_ms=[min(leads), max(leads)],
        post_hoc_late_by_ms=[min(delays), max(delays)],
    )


def compare_rescored_pairs(entries, private):
    """A paired score digest covers each slot's inputs, value, state digest and stop.

    The original 976 rows lack these vectors. Only the fixed 40 reconstructions
    support this comparison. Optional local mode compares the vectors directly.
    """
    rows = {tuple(e["job"]): e["row"] for e in entries}
    vectors = {tuple(e["job"]): d[0]["vectors"] for e, d in zip(entries, private, strict=True)} if private else {}
    counts = Counter()
    for key, on in rows.items():
        if key[-1] != "legacy":
            continue
        off_key = key[:-1] + ("disabled",)
        off = rows[off_key]
        counts["paired_assignments"] += 1
        if not on["path"]:
            counts["before_release"] += 1
            continue
        require(on["release_payload_sha256"] == off["release_payload_sha256"], "decoded handoff differs")
        n = sum(d["index"] >= 0 for d in on["path"])
        require(on["path"][:n] == off["path"][:n], "different reconstructed choice")
        require(on["pools"][:n] == off["pools"][:n], "different reconstructed pool or score digest")
        if private is not None:
            require(vectors[key][:n] == vectors[off_key][:n], "private score, state or segment vector differs")
        counts["assignments_with_joint_choice"] += int(n > 0)
        counts["identical_jointly_accepted_pools"] += n
        counts["identical_jointly_accepted_slots"] += 129 * n
        counts["opposed_empty"] += int(len(on["path"]) > n)
        counts["same_number_of_choices"] += int(len(off["path"]) == n)
        if len(off["path"]) == n:
            require(on["selected"] == off["selected"], "different direct replay endpoint")
    require(
        counts["paired_assignments"] == 20
        and counts["identical_jointly_accepted_pools"] == 150
        and counts["opposed_empty"] == 17,
        "wrong joint replication set",
    )
    return dict(counts)


def verify_short(*, local=False, progress=False):
    require(digest(plan.PANEL) == PANEL_SHA, "short panel data changed")
    _, jobs, _, _ = plan.schedules()
    require(
        digest(plan.PLAN) == PLAN_SHA and digest(plan.PLAN.with_name("restart.md")) == RESTART_SHA,
        "phase two plan changed",
    )
    panel = read(plan.PANEL)
    require(
        panel["completed"]
        and len(panel["jobs"]) == 976
        and panel["manifest_sha256"] == "2b3def251d54e3642cf81cde6d9c1126c4dce19d806816741f53854a13dc16fe",
        "original short-scoring ledger missing or different",
    )
    history = {tuple(r["job"]): r["row"] for r in panel["jobs"] if r["status"] == "completed"}
    require(len(history) == 976 and set(jobs) <= history.keys(), "missing short comparison")
    raw = private_data("short", jobs, progress) if local or progress else None

    def reduced(job, data, wall_ms):
        row = {k: v for k, v in data.items() if k not in ("vectors", "final_pool")}
        row["empty_pool_sha256"] = empty_digest(data["final_pool"])
        return dict(job=list(job), status="completed", row=row, wall_ms=wall_ms)

    if progress:
        entries = [reduced(j, d, wall) for j, (d, wall) in zip(jobs[: len(raw)], raw, strict=True)]
    else:
        entries = public_data("short", jobs)
    for i, entry in enumerate(entries):
        job, private = tuple(entry["job"]), None
        if raw is not None:
            private, wall = raw[i]
            require(entry == reduced(job, private, wall), "short reduction differs")
        short_record(job, entry["row"], history[job], entry["wall_ms"], private)
    if progress:
        return dict(checked=len(entries), scheduled=40)
    rows = [e["row"] for e in entries]
    pools = [p for r in rows for p in r["pools"]]
    return dict(
        jobs=len(rows),
        full_panel_cutoff_check=cutoff_comparison(history),
        fixed_sample_cutoff_check=compare_rescored_pairs(entries, raw),
        decisions=len(pools),
        scored=129 * len(pools),
        accepted=sum(p["winner"] >= 0 for p in pools),
        tied_minimum=sum(p["tied_minima"] > 1 for p in pools),
        direct_last_slots=129 * sum(bool(r["path"]) for r in rows),
        stages=dict(Counter(r["terminal"] for r in rows)),
        direct_selected_ticks=sum(r["end_frame"] for r in rows),
        direct_last_ticks=sum(r["fresh"]["ticks"] for r in rows if r["fresh"]),
        reconstructed_search_ticks=sum(r["search_ticks"] for r in rows),
        ticks=sum(r["ticks"] for r in rows),
        cpu_us=sum(r["cpu_us"] for r in rows),
        internal_ms=sum(r["wall_ms"] for r in rows),
        elapsed_ms=sum(e["wall_ms"] for e in entries),
    )


def verify(*, local=False):
    """Validate complete ledgers. This never accepts partial results."""
    first = verify_first(local=local)
    require(first == read(plan.PUBLIC / FIRST / "summary.json"), "first replay summary differs")
    short = verify_short(local=local)
    require(short == read(plan.PUBLIC / "short" / "summary.json"), "short replay summary differs")
    measured = first["ticks"] + first["additional_measured_ticks"] + short["ticks"]
    upper = measured + first["incomplete_attempt_upper"]
    require(upper <= first["combined_bound"] <= 650_000_000, "validation phase bound")
    return {"first": first, "short": short, "measured_ticks": measured, "upper_including_interruption": upper}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true")
    parser.add_argument("--progress", action="store_true", help="check completed private rows without outcomes")
    parser.add_argument("--phase", choices=("first", "short", "both"), default="both")
    args = parser.parse_args()
    if args.phase == "both" and not args.progress:
        result = verify(local=args.local)
    else:
        result = {
            key: run(progress=args.progress, local=args.local)
            for key, run in (("first", verify_first), ("short", verify_short))
            if args.phase in ("both", key)
        }
    print(json.dumps(result, indent=2))
