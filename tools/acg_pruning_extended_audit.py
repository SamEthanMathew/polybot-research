"""Independently check the 16M factorial and short-scoring panel.

Only reduced files and the standard library are needed by default. No acquisition
driver is imported. The optional local checks compare the sealed inputs and the
private dispatch records. They never run a simulation or print control data.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from datetime import datetime
from functools import lru_cache
from pathlib import Path

if __package__:
    from . import acg_factorial_audit as base
else:
    import acg_factorial_audit as base

require, digest = base.require, base.digest
ROOT, OLD, OUT = base.ROOT, base.SOURCE, base.RESULT
RAW = ROOT / "runs/research/acg-followup"
DOC = ROOT / "docs/research/acg-followup"
GRID = "pruning-factorial-16m"
PANEL = "short-panel"
SEAL = {
    GRID: "064ed3d9bb21f50bd6135904d0193538b95929122920d604577698d6425c1740",
    PANEL: "2b3def251d54e3642cf81cde6d9c1126c4dce19d806816741f53854a13dc16fe",
}
PLAN = {
    GRID: "0487e9a5b7208252e533ad4b5dd1465f8a33723427bddb2edb0a5556095108cb",
    PANEL: "1ea408d0e9e73fe00c5337bdb9be6139e83336e9b5bbdd7ec7f894fbd20b1b9a",
}
HISTORY = {
    "release.json": "55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e",
    "deadline.json": "63de26651169842078356ff4277f86c0a26130caef3b4a79ac1d7aa2f56db905",
    "stops.json": "f85a9ac4e4931d467efbd415ae0910558f15ffa3853386aed6af2491c8ad3a51",
}
FIRST_GRID = "6cb5705543a4351addd8a28d75eeaf8d523da027a32dd0a3206ad57071d82dac"
# Numerical reference lengths and checkpoint crossings copied from the last
# (slowest) TAS entry for each selected track. --local checks the original file.
REFERENCE = {
    "desert-1": (25139, [10728, 13076, 17443]),
    "summer-5": (49763, [7623, 13235, 17382, 23225, 26441, 34245, 44414, 48186]),
    "summer-7": (31129, [8415, 15972, 22144, 26714]),
    "winter-3": (34378, [5795, 9975, 16412, 24264, 25896]),
    "winter-5": (18306, [8603, 12106]),
}
PLAYBACK = ("exchange", "own")
CUTOFFS = ("legacy", "disabled")
ARMS = ("standard", "once")
COMMON = ("b", "base_ms", "stream", "prefix_ticks", "draws", "prefix_sha256", "lock_sha256")


def read(path):
    return json.loads(path.read_text())


def sha_text(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def parameters(study):
    require(digest(DOC / study / "protocol.md") == PLAN[study], "changed local protocol")
    if study == GRID:
        return dict(cap=16_000_000, max_workers=1, original_sha256=FIRST_GRID, plan_sha256=PLAN[GRID])
    return dict(cap=8_000_000, max_workers=6, policy="short", historical_sha256=HISTORY, plan_sha256=PLAN[PANEL])


def first_grid():
    path = OUT / "pruning-factorial/factorial.json"
    require(digest(path) == FIRST_GRID, "changed 8M input ledger")
    base.verify()
    return {tuple(j["job"]): j["row"] for j in read(path)["jobs"]}


def private_status(study, schedule):
    folder = RAW / study
    require(digest(folder / "manifest.json") == SEAL[study], "private manifest mismatch")
    plan, dispatch = read(folder / "manifest.json"), read(folder / "dispatch.json")
    require(plan["study"] == study and plan["parameters"] == parameters(study), "private parameters differ")
    require(plan["schedule"] == [list(job) for job in schedule], "private schedule differs")
    require(dispatch["manifest_sha256"] == SEAL[study], "dispatch commitment differs")
    require([tuple(j["job"]) for j in dispatch["jobs"]] == schedule, "dispatch order differs")
    require(len(plan["files"]) == (123 if study == GRID else 227), "unexpected input count")
    for name, checksum in plan["files"].items():
        require(digest(Path(name)) == checksum, "private input checksum mismatch")
    meta = read(ROOT / "results/research/acg-audit/replay.json")["tracks"]
    for track, expected in REFERENCE.items():
        laps = meta[track]["tas"]
        require((laps[-1]["frames"], laps[-1]["crossings"]) == expected, "reference timing mismatch")
        require(laps[-1]["frames"] == max(r["frames"] for r in laps), "wrong reference source")
    if study == GRID:
        source = (ROOT / "tools/acg_pruning_factorial_run.mjs").read_bytes()
        extended = (ROOT / "tools/acg_pruning_factorial16_run.mjs").read_bytes()
        require(source.count(b"cap=8000000") == 1 and extended == source.replace(b"cap=8000000", b"cap=16000000"),
                "driver change exceeds the stated cap replacement")
    return dispatch


def private_job(study, index, status):
    """Read a completed private result without returning its recording."""
    path = RAW / study / f"job-{index:04d}.json"
    require(digest(path) == status["private_sha256"], "changed private output")
    original = read(path)
    require(original["manifest_sha256"] == SEAL[study] and original["job"] == status["job"], "private job differs")
    start, end = map(datetime.fromisoformat, (status["started"], status["ended"]))
    require(end >= start and status["wall_ms"] <= 1000 * ((end - start).total_seconds() + 1), "invalid job time")
    data = original["data"]
    row = data["row"]
    success = row["terminal"] == "finish"
    require(("recording" in row) == success, "recording presence differs")
    row.pop("recording", None)
    return dict(job=status["job"], status="completed", wall_ms=status["wall_ms"], row=row,
                verification=data["verification"])


def entries(study, schedule, local, progress):
    target = OUT / study / "results.json"
    dispatch = private_status(study, schedule) if local or progress else None
    if progress:
        # An incomplete study is never a reduced archive or a source of final findings.
        return [private_job(study, i, status) for i, status in enumerate(dispatch["jobs"])
                if status["status"] == "completed"]
    ledger = read(target)
    require(ledger["completed"] is True and ledger["study"] == study, "unfinished or unexpected study")
    require(ledger["manifest_sha256"] == SEAL[study] and ledger["parameters"] == parameters(study),
            "parameters or manifest digest differ")
    items = ledger["jobs"]
    require([tuple(j["job"]) for j in items] == schedule, "missing, duplicate or reordered job")
    require(all(j["status"] == "completed" for j in items), "incomplete public result")
    if dispatch:
        require(dispatch["completed"] and dispatch["result_sha256"] == digest(target), "public/private digest differs")
        for i, (status, entry) in enumerate(zip(dispatch["jobs"], items, strict=True)):
            require(status["status"] == "completed", "private job unfinished")
            private = private_job(study, i, status)
            require(all(entry[k] == v for k, v in private.items()), f"reduced row differs at {i}")
    return items


@lru_cache(maxsize=256)
def draw_counts(stream, limit):
    return base.pulse_counts(stream, (limit + 999) // 1000)


def summary(rows):
    """Retain all failures, ties and slower laps as zeros in the gain calculation."""
    gains = [max(0, r["base_ms"] - (r["finish_ms"] or r["base_ms"])) for r in rows]
    return dict(n=len(rows), stages=dict(Counter(r["terminal"] for r in rows)),
                improved=sum(g > 0 for g in gains), total_gain_ms=sum(gains), ticks=sum(r["ticks"] for r in rows),
                decisions=sum(len(r["path"]) for r in rows), committed=sum(
                    p["index"] >= 0 for r in rows for p in r["path"]),
                cpu_us=sum(r["cpu_us"] for r in rows), internal_elapsed_ms=sum(r["wall_ms"] for r in rows))


def verification(item, progress):
    row, replay = item["row"], item["verification"]
    finish = row["terminal"] == "finish"
    require("recording" not in row, "private controls in reduced data")
    require(all(type(x) is int and x >= 0 for x in (row["cpu_us"], row["wall_ms"], item["wall_ms"])), "bad timing")
    require(item["wall_ms"] + 1 >= row["wall_ms"], "internal timing exceeds total job time")
    if not progress:
        require(item["acquisition_verifier_calls"] == int(finish), "incorrect acquisition verifier count")
        require(item["acquisition_verification_replay_ticks"] == (row["finish_ms"] or 0), "incorrect replay work")
    if not finish:
        require(replay is row["finish_ms"] is row["verified"] is row["input_sha256"] is None, "spurious finish data")
        return
    require(row["verified"] is True and sha_text(row["input_sha256"]), "invalid verified input digest")
    require(replay and replay["fresh_process_verified"] is True and replay["verifier_calls"] == 1, "missing fresh check")
    t, ref = REFERENCE[row["track"]]
    require(replay["verification_replay_ticks"] == t + 2 * row["finish_ms"], "incorrect fresh replay charge")
    require(all(type(replay[k]) is int and replay[k] >= 0 for k in ("wall_ms", "cpu_us")), "invalid fresh timing")
    require(replay["reference_crossings"] == ref, "reference crossings differ")
    observed = replay["candidate_crossings"]
    require(len(observed) == len(ref) and observed == sorted(observed), "missing or unordered checkpoints")
    require(0 < observed[0] <= observed[-1] <= row["finish_ms"], "crossing outside replay")
    violations = [dict(checkpoint=i, frame=c, limit=ref[i] + 2000)
                  for i, c in enumerate(observed) if c > ref[i] + 2000]
    require(violations == replay["strict_violations"], "strict crossing report differs")
    require(not violations or row["cutoff"] == "disabled", "unresolved legacy crossing on a verified finish")


def accounting(items):
    checked = [x["verification"] for x in items if x["verification"] is not None]
    return dict(acquisition_replay_ticks=sum(j["acquisition_verification_replay_ticks"] for j in items),
                acquisition_verifier_calls=sum(j["acquisition_verifier_calls"] for j in items),
                additional_replay_ticks=sum(c["verification_replay_ticks"] for c in checked),
                additional_verifier_calls=sum(c["verifier_calls"] for c in checked),
                additional_replay_cpu_us=sum(c["cpu_us"] for c in checked),
                additional_replay_elapsed_ms=sum(c["wall_ms"] for c in checked),
                aggregate_job_elapsed_ms=sum(j["wall_ms"] for j in items))


def verify_16m(*, local=False, progress=False):
    original = first_grid()
    historical = {base.key(r, 6): r for r in read(OLD / "deadline.json")["rows"]}
    items = entries(GRID, list(original), local, progress)
    censored = []
    for entry in items:
        job, row = tuple(entry["job"]), entry["row"]
        prior = original[job]
        require(base.key(row) == job and row["terminal"] != "budget", "16M job mismatch or unexpected censor")
        verification(entry, progress)
        t = REFERENCE[job[0]][0]
        require(row["base_ms"] == t, "wrong starting lap")
        counts = draw_counts(row["stream"], t + 300)
        base.check_path(row, 16_000_000, counts)
        maximum = t + 9000 + sum(base.reservation(a, t + 300, job[6]) for a in range(9000, t + 300, 1000))
        require(row["ticks"] <= maximum < row["cap"], "16M bound differs")
        require(all(row[k] == prior[k] for k in COMMON), "changed input, release or draws")
        n = len(prior["path"])
        require(row["path"][:n] == prior["path"], "decision prefix changed")
        if prior["terminal"] == "budget":
            require(len(row["path"]) > n and row["path"][n]["a"] == prior["end_frame"], "false continuation")
            require(t + row["prefix_ticks"] + sum(p["steps"] for p in row["path"][:n]) == prior["ticks"],
                    "prior partial work differs")
            censored.append(row["track"])
        else:
            fields = set(prior) - {"cpu_us", "wall_ms", "cap"}
            require(set(row) == set(prior) and all(row[k] == prior[k] for k in fields), "uncensored 8M record changed")
        matched = job[-2:] == ("original", "disabled")
        if matched:
            reference = historical[job[:6]]
            fields = COMMON + ("ticks", "finish_ms", "terminal", "end_frame", "input_sha256", "verified")
            require(all(row[k] == reference[k] for k in fields), "16M historical control differs")
            require([{k: p[k] for k in ("a", "index", "steps", "draws")} for p in row["path"]] == reference["path"],
                    "16M historical decision sequence differs")
        if not progress:
            require(entry["prior_terminal"] == prior["terminal"] and entry["matched_prior_decisions"] == n,
                    "wrong comparison to 8M")
            require(entry["historical_match"] is (True if matched else None), "wrong historical comparison label")
    if progress:
        return {"checked_completed_records": len(items), "scheduled": len(original)}
    require(censored == ["summer-7", "winter-3"], "missing previously censored cells")
    rows = [j["row"] for j in items]
    by_arm = {f"{p}_{c}": summary([r for r in rows if (r["policy"], r["cutoff"]) == (p, c)])
              for p, c in base.TREATMENTS}
    return dict(prior_censors=censored, totals=summary(rows), conditions=by_arm, verification=accounting(items),
                expired_at_horizon=sum(p["expired_at_horizon"] for r in rows for p in r["path"]))


def stream_for(row):
    stream = 280_000_000 + 100_000 * base.TRACKS.index(row["track"]) + 1000 * row["seed"] + row["worker"]
    require(row["stream"] == stream, "wrong random stream")
    t, _ = REFERENCE[row["track"]]
    require(row["base_ms"] == t and row["b"] in (1000, 2000), "wrong starting lap or prefix length")
    require(7 <= row["seed"] <= 11 and 0 <= row["worker"] < 8, "invalid label")
    counts = draw_counts(stream, t + 300)
    require(row["draws"] == counts[(row["b"] + 8000) // 1000], "wrong pre-release draw count")
    return counts


def check_decisions(row, short):
    counts = stream_for(row)
    stop, limit = row["b"] + 8000, row["base_ms"] + 300
    frame, path = row["prefix_ticks"], row["path"]
    work = row["base_ms"] + frame
    terminal = row["terminal"]
    require(terminal in ("finish", "limit", "deadline", "no_candidate"), "invalid terminal label")
    require((terminal == "deadline") == (not path) == (row["release"] is None), "incorrect pre-release status")
    require(frame < stop if terminal == "deadline" else frame == stop, "wrong actual playback duration")
    if short:
        require(row["policy"] == "short" and row["cap"] == 8_000_000, "wrong short policy or cap")
        maximum = row["base_ms"] + stop + 130 * (limit - stop)
        require(row["ticks"] <= maximum <= row["cap"], "wrong short policy bound")
    for i, step in enumerate(path):
        last = i + 1 == len(path)
        require(frame == step["a"] < limit and step["draws"] == counts[frame // 1000 + 1], "wrong decision or draws")
        require(-1 <= step["index"] <= 128, "invalid chosen slot")
        committed = step["index"] >= 0
        require((not committed) == (last and terminal == "no_candidate"), "empty pool stage differs")
        end = min(frame + 1000, limit)
        bound = base.reservation(frame, limit, "short" if short else "original")
        next_frame = row["finish_ms"] if last and terminal == "finish" else end
        require(frame < next_frame <= end, "bad commitment or finish tick")
        duration = next_frame - frame if committed else 0
        require(129 + duration <= step["steps"] <= bound, "impossible charged decision work")
        if short:
            require(work + bound <= row["cap"], "short reservation exceeds cap")
            require(0 <= step["finite"] <= 129 and committed == (step["finite"] > 0), "bad finite count")
            require(0 <= step["finite_expired"] == step["expired_at_horizon"] <= step["finite"], "bad expiry count")
            # None of the five reference + 2,001 ms ticks is a scoring endpoint.
            require(step["expired_at_horizon"] == 0, "unexpected guard expiry on a scoring boundary")
            if row["cutoff"] == "disabled":
                require(step["finite"] == 129, "pruning without an intermediate cutoff")
                require(step["steps"] >= 130 * duration, "charged less than the earliest winning completion")
        frame += duration
        work += step["steps"]
    require(row["ticks"] == work and row["end_frame"] == frame, "total work or final frame differs")
    if terminal == "limit":
        require(frame == limit, "wrong finish-time limit")
    if terminal == "finish":
        require(frame == row["finish_ms"] and row["verified"] is True and sha_text(row["input_sha256"]),
                "invalid finish")
    else:
        require(row["finish_ms"] is row["input_sha256"] is row["verified"] is None, "spurious success")


def historical_panel():
    for name, expected in HISTORY.items():
        require(digest(OLD / name) == expected, "changed original study")
    rows = {}
    for source, guard in (("release", "legacy"), ("deadline", "disabled")):
        for row in read(OLD / (source + ".json"))["rows"]:
            if row["h"] != 8000:
                continue
            job = base.key(row, 6) + (guard,)
            require(not row["control"] and job not in rows, "unexpected or duplicate historical case")
            check_decisions(row, False)
            rows[job] = row
    pairs = sorted({key[:3] for key in rows})
    require(Counter(k[0] for k in pairs) == dict(zip(base.TRACKS, (30, 38, 24, 23, 7))), "wrong track composition")
    schedule = [p + (receiver, 8000, mode, cut) for p in pairs for receiver in ARMS
                for mode in PLAYBACK for cut in CUTOFFS]
    require(len(schedule) == len(rows) == 976 and set(schedule) == set(rows), "incomplete historical comparison")
    stops = {base.key(r, 6): r for r in read(OLD / "stops.json")["rows"]}
    missed = {j[:6] for j, r in rows.items() if j[-2:] == ("exchange", "legacy")
              and (not r["path"] or r["path"][0]["index"] < 0)}
    require(set(stops) == missed and len(missed) == 146, "first-pool coverage differs")
    for job, old in stops.items():
        history = rows[job + ("legacy",)]
        require(old["initial"]["at"] == history["prefix_ticks"] and history["terminal"] == old["terminal"]
                and old["ticks"] == history["ticks"], "historical stop mismatch")
        for event in (old["initial"], *old["stops"]):
            limit = REFERENCE[job[0]][1][event["cp"]] + 2000
            require(event["cutoff"] == limit and event["late"] == (event["at"] > limit), "wrong legacy cutoff")
        if old["stops"]:
            expected = old["stops"][0]
            require(expected["cp"] == old["initial"]["cp"], "prior pending checkpoint changed before timeout")
            require(history["path"][0]["steps"] == 129 * (expected["at"] - history["prefix_ticks"]),
                    "historical stopped rollout charges differ")
    return rows, schedule, stops


def check_crossings(item):
    """Distinguish selected-car crossings from projected candidate stops."""
    row = item["row"]
    guard = row["cutoff"] == "legacy"
    deadlines = [c + 2000 for c in REFERENCE[row["track"]][1]]
    cp, tick = row["playback_end_cp"], row["prefix_ticks"]
    require(0 <= cp <= len(deadlines) and sha_text(row["playback_end_state_sha256"]), "invalid handoff record")
    early = guard and cp < len(deadlines) and tick > deadlines[cp]
    require(early == (row["terminal"] == "deadline"), "fixed playback guard mismatch")
    if early:
        require(tick == deadlines[cp] + 1, "incorrect early exit tick")
    for crossed in row["committed_crossings"]:
        require(crossed["cp"] == cp < len(deadlines) and tick <= crossed["frame"] <= row["end_frame"],
                "out-of-order committed checkpoint")
        require(crossed["frame"] > row["prefix_ticks"], "crossing during prefix counted as a commitment")
        cp += 1
        tick = crossed["frame"]
    if item["verification"]:
        actual = item["verification"]["candidate_crossings"]
        before = sum(t <= row["prefix_ticks"] for t in actual)
        require(before == row["playback_end_cp"], "fresh replay differs at release")
        require(row["committed_crossings"] == [dict(cp=i, frame=t) for i, t in enumerate(actual) if i >= before],
                "fresh replay omits or changes a committed crossing")
    slots = row["final_pool"]
    if row["terminal"] != "no_candidate":
        require(slots is None, "spurious empty-pool data")
        return
    require(guard and [s["index"] for s in slots] == list(range(129)), "missing or repeated final slot")
    begin = row["end_frame"]
    end = min(row["base_ms"] + 300, begin + 1000)
    work = 0
    for slot in slots:
        require(cp <= slot["cp"] < len(deadlines), "candidate reports a checkpoint already passed")
        require(slot["deadline"] == deadlines[slot["cp"]], "wrong candidate cutoff")
        require(begin < slot["frame"] == slot["deadline"] + 1 < end, "wrong timeout relation to scoring endpoint")
        work += slot["frame"] - begin
    require(work == row["path"][-1]["steps"], "slot-level work does not sum to decision charge")


def check_panel_item(item, old, pilot, first, progress):
    job, row = tuple(item["job"]), item["row"]
    require(base.key(row, 6) + (row["cutoff"],) == job and row["control"] is False, "wrong short panel condition")
    reference = old[job]
    require(all(row[k] == reference[k] for k in COMMON + ("release",)), "historical handoff differs")
    require((row["terminal"] == "deadline") == (reference["terminal"] == "deadline"), "early exit changed")
    check_decisions(row, True)
    verification(item, progress)
    check_crossings(item)
    for d, archived in zip(row["path"], reference["path"]):
        require((d["a"], d["draws"]) == (archived["a"], archived["draws"]), "common draws differ")
    old_key = job[:-1] + ("short", job[-1])
    if not progress:
        require(item["pilot_match"] is (True if old_key in pilot else None), "pilot comparison label differs")
    for comparison in (first, pilot):
        if old_key not in comparison:
            continue
        prior = comparison[old_key]
        require(all(row[k] == prior[k] for k in prior if k not in ("cpu_us", "wall_ms", "path")),
                "earlier short-policy record differs")
        reduced = [{k: v for k, v in d.items() if k != "finite_expired"} for d in row["path"]]
        require(reduced == prior["path"], "earlier short-policy decision path differs")


def stage(row):
    if row["terminal"] == "no_candidate":
        return "first_empty" if len(row["path"]) == 1 else "later_empty"
    return row["terminal"]


def paired(pairs):
    """Directed transitions including the changed failures and retained gains."""
    completion = Counter(both=0, first_only=0, second_only=0, neither=0)
    stages, gains = Counter(), Counter(first=0, second=0, tie=0)
    same_times, same_inputs = 0, 0
    for left, right in pairs:
        require(base.key(left, 4) == base.key(right, 4) and left["base_ms"] == right["base_ms"],
                "transition pairs different receivers")
        a, b = stage(left), stage(right)
        stages[f"{a}_to_{b}"] += 1
        completion[{(True, True): "both", (True, False): "first_only", (False, True): "second_only",
                    (False, False): "neither"}[a == "finish", b == "finish"]] += 1
        if a == b == "finish":
            same_times += left["finish_ms"] == right["finish_ms"]
            same_inputs += left["input_sha256"] == right["input_sha256"]
        g, h = [max(0, row["base_ms"] - (row["finish_ms"] or row["base_ms"])) for row in (left, right)]
        gains["first" if g > h else "second" if h > g else "tie"] += 1
    return dict(completion=dict(completion), stage_changes=dict(stages), better_gain=dict(gains),
                same_finish_times=same_times, same_finished_inputs=same_inputs)


def contrasts(conditions, tracks):
    """Report all one-factor changes on paired receivers."""
    results = {}
    for dim in range(3):
        for a in conditions:
            second = ("short", "exchange", "disabled")[dim]
            if a[dim] == second:
                continue
            b = a[:dim] + (second,) + a[dim + 1:]
            first, other = conditions[a], conditions[b]
            require(first.keys() == other.keys(), "comparison receiver set differs")
            name = "_".join(a) + "__" + "_".join(b)
            results[name] = paired((first[j], other[j]) for j in first if j[0] in tracks)
    return results


def crossing_bin(frame, deadline):
    if frame < deadline:
        return "before_deadline"
    if frame == deadline:
        return "on_deadline"
    if frame == deadline + 1:
        return "one_tick_late"
    return "later"


def boundaries(items):
    """Full replays include the prefix. Committed-car records start after handoff."""
    categories = {}
    for guard in CUTOFFS:
        records = [e for e in items if e["row"]["cutoff"] == guard]
        committed, full = Counter(), Counter()
        overdue, expired, finite_expired, slots = 0, 0, 0, 0
        for entry in records:
            row = entry["row"]
            ref = REFERENCE[row["track"]][1]
            for event in row["committed_crossings"]:
                committed[crossing_bin(event["frame"], ref[event["cp"]] + 2000)] += 1
            if entry["verification"]:
                replay = entry["verification"]
                overdue += bool(replay["strict_violations"])
                for frame, instant in zip(replay["candidate_crossings"], ref, strict=True):
                    full[crossing_bin(frame, instant + 2000)] += 1
            for decision in row["path"]:
                expired += decision["expired_at_horizon"]
                finite_expired += decision["finite_expired"]
                slots += 129
        categories[guard] = dict(post_release_committed=dict(committed), all_successful_replay_crossings=dict(full),
                                 finishes_with_violation=overdue, slots=slots, expired_at_endpoint=expired,
                                 finite_and_expired=finite_expired)
    return categories


def original_misses(stops, short):
    """Follow the original pending checkpoint, even when a new path changes course."""
    results = {}
    for label, wait in (("inside_first_second", False), ("later_prediction", True)):
        cases = {job: r for job, r in stops.items() if r["stops"] and
                 (r["stops"][0]["at"] - r["initial"]["at"] > 1000) == wait}
        require(len(cases) == (100 if wait else 40), "incorrect diagnostic stratum")
        for guard in CUTOFFS:
            first, actions, stage_counts, crossings = Counter(), Counter(), Counter(), Counter()
            identical, total_slots, same_slots = 0, 0, 0
            for job, old in cases.items():
                row = short[job + (guard,)]
                target, = old["stops"]
                require(row["playback_end_cp"] == target["cp"], "different pending checkpoint at handoff")
                first[row["path"][0]["finite"]] += 1
                actions[sum(d["index"] >= 0 for d in row["path"])] += 1
                stage_counts[stage(row)] += 1
                actual = next((x["frame"] for x in row["committed_crossings"] if x["cp"] == target["cp"]), None)
                if actual is not None:
                    crossings[crossing_bin(actual, target["cutoff"])] += 1
                elif row["end_frame"] < target["cutoff"]:
                    crossings["stopped_before_deadline"] += 1
                else:
                    crossings["unpassed_at_or_beyond_deadline"] += 1
                slots = row["final_pool"] or []
                same = sum((s["frame"], s["cp"], s["deadline"]) == (target["at"], target["cp"], target["cutoff"])
                           for s in slots)
                identical += same == 129
                total_slots += len(slots)
                same_slots += same
            results[label + "_" + guard] = dict(n=len(cases), first_finite_histogram=dict(first),
                committed_histogram=dict(actions), stages=dict(stage_counts), original_checkpoint=dict(crossings),
                identical_empty_pools=identical, empty_pool_slots=total_slots, identical_slots=same_slots)
    return results


def grouped(conditions, tracks):
    output = {}
    for label, by_receiver in conditions.items():
        rows = [r for key, r in by_receiver.items() if key[0] in tracks]
        stats = summary(rows)
        stats["detailed_stages"] = dict(Counter(stage(r) for r in rows))
        output["_".join(label)] = stats
    return {"conditions": output, "paired": contrasts(conditions, tracks)}


def verify_panel(*, local=False, progress=False):
    prior = first_grid()
    old, schedule, stops = historical_panel()
    pilot = {tuple(j["job"]) + ("legacy",): j["row"] for j in read(OUT / "pruning/pilot.json")["jobs"]
             if j["job"][-1] == "short"}
    items = entries(PANEL, schedule, local, progress)
    short, prefix, locks, states = {}, {}, {}, {}
    pair_states = Counter()
    for entry in items:
        job, row = tuple(entry["job"]), entry["row"]
        check_panel_item(entry, old, pilot, prior, progress)
        short[job] = row
        require(prefix.setdefault(job[:4], row["prefix_sha256"]) == row["prefix_sha256"], "changed prefix")
        donor = row["receiver"] if row["mode"] == "own" else ARMS[1 - ARMS.index(row["receiver"])]
        require(locks.setdefault(job[:3] + (donor,), row["lock_sha256"]) == row["lock_sha256"], "changed playback")
        if row["release"] is not None:
            state = (row["playback_end_state_sha256"], row["playback_end_cp"])
            require(states.setdefault(job[:-1], state) == state, "exposed release state changed across guards")
            pair_states[job[:-1]] += 1
    if progress:
        return {"checked_completed_records": len(items), "scheduled": len(schedule)}
    require(len(prefix) == len(locks) == 244, "missing receiver or donor")
    require(Counter(pair_states.values()) == {2: 482, 1: 6}, "wrong count of comparable handoffs")
    require(sum(j["pilot_match"] is True for j in items) == 4, "wrong number of pilot matches")
    require(sum(r["terminal"] == "deadline" for r in short.values()) == 6, "changed fixed-playback exits")

    # The deadline + 1 guard tick may escape polling on a crossing step.
    # It cannot coincide with any planned scoring endpoint on this panel.
    for t, reference in REFERENCE.values():
        require(not any((cp + 2001) % 1000 == 0 or cp + 2001 == t + 300 for cp in reference),
                "unexpected coincidence of score and expiry tick")
    conditions = {}
    for policy, data in (("original", old), ("short", short)):
        for job, row in data.items():
            group = conditions.setdefault((policy, job[-2], job[-1]), {})
            require(job[:4] not in group, "duplicate receiver in panel")
            group[job[:4]] = row
    require(len(conditions) == 8 and all(len(by_id) == 244 for by_id in conditions.values()),
            "incomplete comparison strata")
    upper = sum(r["base_ms"] + r["b"] + 8000 + 130 * (r["base_ms"] + 300 - r["b"] - 8000)
                for r in short.values())
    require(upper == 3_419_860_608, "wrong total charge bound")
    return dict(totals=summary(list(short.values())), verification=accounting(items),
                handoffs_compared=sum(n == 2 for n in pair_states.values()), boundaries=boundaries(items),
                original_misses=original_misses(stops, short), overall=grouped(conditions, REFERENCE),
                by_track={track: grouped(conditions, (track,)) for track in REFERENCE})


def verify(*, local=False, progress=False):
    """Verify both complete reduced studies. Use progress=True for completed private rows only."""
    return {GRID: verify_16m(local=local, progress=progress), PANEL: verify_panel(local=local, progress=progress)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", choices=["both", GRID, PANEL], default="both")
    parser.add_argument("--local", action="store_true", help="also check local manifests, dispatch and private results")
    parser.add_argument("--progress", action="store_true", help="check completed private records only, without findings")
    parser.add_argument("--details", action="store_true", help="include transitions and track-level results")
    args = parser.parse_args()
    check = {"both": verify, GRID: verify_16m, PANEL: verify_panel}[args.study]
    report = check(local=args.local, progress=args.progress)
    if not args.progress and not args.details and args.study != GRID:
        panel = report[PANEL] if args.study == "both" else report
        panel.pop("by_track")
        panel.pop("overall")
    print(json.dumps(report, sort_keys=True, indent=2))
