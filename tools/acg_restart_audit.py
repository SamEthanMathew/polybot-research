"""Independent reconstruction of the restart study from public reduced ledgers.

Standard library only. This module neither imports the allocation and acquisition
programs nor opens game assets. It checks recorded evidence and can replay the
allocation, not the game. Pass require_stock=True for a complete final audit.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from bisect import bisect_left, bisect_right
from collections import Counter
from functools import cache
from itertools import permutations, product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "results/research"
OUT = ROOT / "acg-followup/restarts"
PHASES = {"baseline": (0,), "fresh": (1, 2, 3)}
TRACKS = ("desert-1", "summer-5", "summer-7", "winter-3", "winter-5")
ARMS = ("standard", "once")
KEY = ("track", "seed", "worker", "receiver")
STATE = (
    "playback_input_sha256",
    "playback_state_sha256",
    "playback_position_sha256",
    "playback_heading_deg",
    "playback_checkpoint",
)
PLAN = "82a1344b8a9a783f502399cac5e045f8854ea574b7aa6cff220e3ccdfdfddf5a"
ARCHIVE = {
    "release": "55e96c7432a82038f25a91cdc8bd1e2b5c036d66b8ce6802cb6979e758f3946e",
    "deadline": "63de26651169842078356ff4277f86c0a26130caef3b4a79ac1d7aa2f56db905",
    "stops": "f85a9ac4e4931d467efbd415ae0910558f15ffa3853386aed6af2491c8ad3a51",
    "development": "13e862f7c9b5b8a5f2f1b0fbd8b00f40f5c18748fcb90c22f6f8ee356f9361ce",
}
# Reconstructed separately from nine historical datasets and the 144 layout labels.
PRIOR_HASH = "81c6147579d96962e1efb9d64e096772e0e58f69643f8d7fd5b99362970251c0"
SCHEDULE_HASH = "838f86e3d21f3283c28400c88dc251868c0f85441f3c59f7cbf54778b0399f05"
RING, STRIDE = 1 << 32, 0x6D2B79F5


def check(condition, *message):
    if not condition:
        raise ValueError(" — ".join(map(str, message)))


def is_hash(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value) is not None


def unique(items):
    value = dict(items)
    check(len(items) == len(value), "duplicate JSON field")
    check(not ({"recording", "recordings", "keys", "controls", "tape", "trackData"} & value.keys()), "private field")
    return value


def digest(obj):
    raw = json.dumps(obj, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def read(path):
    raw = path.read_bytes()
    return json.loads(raw, object_pairs_hook=unique), hashlib.sha256(raw).hexdigest()


def archived(name):
    folder = "acg-extension" if name == "development" else "acg-exchange"
    data, checksum = read(ROOT / folder / f"{name}.json")
    check(checksum == ARCHIVE[name], name, "changed archive")
    return data["rows"]


def identity(row):
    return tuple(row[k] for k in KEY)


def selected(name):
    rows = [r for r in archived(name) if not r.get("control") and r["mode"] == "exchange" and r["h"] == 8000]
    out = {identity(r): r for r in rows}
    check(len(out) == len(rows), name, "repeated receiver")
    return out


def schedule(prior, original):
    """Search the ordered circle of prior states, testing only adjacent neighbours."""
    check(len(prior) == 1804 and digest(prior) == PRIOR_HASH, "wrong prior-label inventory")
    inverse = pow(STRIDE, -1, RING)
    occupied = sorted(v * inverse % RING for v in prior)
    pairs = sorted({k[:3] for k in original})
    records = {p: [original[*p, "standard"]["stream"]] for p in pairs}
    for p, labels in records.items():
        check(labels[0] in prior and labels[0] == original[*p, "once"]["stream"], p, "original stream")
    for wave in range(3):
        for i, p in enumerate(pairs):
            start = 910_000_000 + 1_000_000 * wave + 1000 * i
            for trial in range(start, start + 1000):
                x = trial * inverse % RING
                j = bisect_left(occupied, x)
                gap = min((x - occupied[j - 1]) % RING, (occupied[j % len(occupied)] - x) % RING)
                if gap >= 100_000:
                    occupied.insert(j, x)
                    records[p].append(trial)
                    break
            else:
                raise ValueError(f"no available stream for {p}")
    rows = [dict(track=t, seed=s, worker=w, labels=seq) for (t, s, w), seq in records.items()]
    check(digest(rows) == SCHEDULE_HASH, "unexpected reconstructed schedule")
    return records


def poisson_cdf():
    """The tail beyond 16 operations is below the resolution of a 32-bit draw."""
    term = math.exp(-0.5)
    values = [term]
    for n in range(1, 17):
        term *= 0.5 / n
        values.append(values[-1] + term)
    check(values[-1] > (RING - 1) / RING, "insufficient CDF coverage")
    return values


CDF = poisson_cdf()


@cache
def draw_counts(stream, limit):
    """Skip data-independent window draws but reconstruct the operation mix."""
    used = 0

    def draw():
        nonlocal used
        used += 1
        n = (stream + STRIDE * used) % RING
        n = ((n ^ (n >> 15)) * (n | 1)) % RING
        n ^= (n + (n ^ (n >> 7)) * (n | 61)) % RING
        return (n ^ (n >> 14)) / RING

    result = [0]
    for _ in range(0, limit, 1000):
        for _ in range(128):
            for _ in range(1 + bisect_left(CDF, draw())):
                phase = 0.5 < draw() <= 0.7
                used += 5 if phase else 4
        result.append(used)
    check(used < 100_000, stream, "draw envelope")
    return result


def ceiling(row, direct=True):
    """Sum four overlapping seconds of lookahead by layer, including the clipped last segment."""
    t = row["base_ms"]
    limit = t + 300
    remaining = limit - row["b"] - 8000
    check(remaining > 0, "handoff after final allowance")
    horizons = sum(max(0, remaining - offset) for offset in (0, 1000, 2000, 3000))
    # Full playback plus the maximum total committed distance is exactly limit.
    return t + limit + 129 * horizons + (t + 3 * limit if direct else 0)


def cost(row, direct=True):
    finish = row["finish_ms"]
    return row["ticks"] + (row["base_ms"] + 3 * finish if direct and finish is not None else 0)


def check_pass(row):
    key = identity(row)
    end, start = row["end_frame"], row["b"] + 8000
    limit, played = row["base_ms"] + 300, row["prefix_ticks"]
    path, terminal, finish = row["path"], row["terminal"], row["finish_ms"]
    counts = draw_counts(row["stream"], limit)
    check(row["draws"] == counts[start // 1000], key, "skipped draws")
    check(row["b"] in (1000, 2000) and row["b"] <= played <= start < limit, key, "playback interval")
    check(row["cpu_us"] > 0 and row["wall_ms"] > 0, key, "missing timing")
    check((terminal == "deadline") == (not path) == (row["release"] is None), key, "playback status")
    check((finish is not None) == (terminal == "finish"), key, "finish label")
    check(row["verified"] is (True if finish else None), key, "unverified finish")
    check(is_hash(row["input_sha256"]) if finish else row["input_sha256"] is None, key, "finish input")
    if not path:
        check(played == end, key, "playback terminal")
    else:
        check(played == start and start <= end <= limit, key, "replanning clock")
        last = path[-1]["a"]
        if terminal == "no_candidate":
            check(last == end, key, "empty last decision")
        else:
            check(terminal in {"limit", "finish"} and end == (finish or limit), key, "terminal status")
            check(last < end <= last + 1000, key, "commitment length")
    ticks = row["base_ms"] + played
    for i, q in enumerate(path):
        at = start + i * 1000
        commit = min(end - at, 1000)
        check(q["a"] == at < limit and q["draws"] == counts[at // 1000 + 1], key, "decision clock or draws")
        check(0 <= commit <= 1000 and -1 <= q["index"] <= 128, key, "commitment or index")
        check((q["index"] == -1) == (commit == 0), key, "chosen action status")
        check(129 <= q["steps"] - commit <= 129 * min(4000, limit - at), key, "rollout cost")
        ticks += q["steps"]
    check(ticks == row["ticks"] <= ceiling(row, False) and cost(row) <= ceiling(row), key, "recorded work")


def history():
    guarded, disabled, blocked = (selected(n) for n in ("release", "deadline", "stops"))
    arms = {
        (r["track"], r["seed"], r["worker"], r["scheme"]): r for r in archived("development") if r["scheme"] in ARMS
    }
    eligible = {p for p in {k[:3] for k in arms} if all(arms[*p, a]["verified"] for a in ARMS)}
    expected = {(*p, a) for p in eligible for a in ARMS}
    check(len(eligible) == 122 and expected == guarded.keys() == disabled.keys(), "wrong historical cohort")
    check(Counter(k[0] for k in expected) == dict(zip(TRACKS, (60, 76, 48, 46, 14), strict=True)), "layout counts")
    targets, stages = {}, {}
    for k, r in guarded.items():
        off = disabled[k]
        check_pass(r)
        check_pass(off)
        for name in ("stream", "draws", "base_ms", "b", "lock_sha256", "prefix_sha256", "input_sha256", "finish_ms"):
            check(r[name] == off[name], k, f"archived mismatch in {name}")
        check(off["terminal"] in ("limit", "finish"), k, "unexpected unguarded stop")
        check(arms[k]["base_ms"] == r["base_ms"] and arms[k]["first_split"] + 1000 == r["b"], k, "receiver cut")
        times = [arms[*k[:3], a]["finish_ms"] for a in ARMS]
        check(min(times) > r["b"] + 8000, k, "insufficient playback tape")
        targets[k] = (r["base_ms"], arms[k]["finish_ms"], min(*times, r["base_ms"]))
        stage = r["terminal"]
        if k in blocked:
            stop = blocked[k]
            initial = stop["initial"]
            check(initial["at"] == r["prefix_ticks"] and stop["terminal"] == stage, k, "initial stop")
            if stage == "deadline":
                check(not stop["stops"] and initial["at"] == initial["cutoff"] + 1, k, "deadline tick")
                check(r["draws"] == stop["draws"], k, "playback stop draws")
            else:
                (miss,) = stop["stops"]
                elapsed = miss["at"] - initial["at"]
                check(miss["n"] == 129 and miss["at"] == initial["cutoff"] + 1, k, "slot failures")
                check(stage == "no_candidate" and len(r["path"]) == 1, k, "first empty pool")
                check(r["path"][0]["steps"] == 129 * elapsed and r["path"][0]["draws"] == stop["draws"], k, "slots")
                stage = "within_action" if elapsed <= 1000 else "forecast"
        elif stage == "no_candidate":
            check(len(r["path"]) > 1, k, "untraced first failure")
            stage = "later_empty"
        stages[k] = stage
    check(
        Counter(stages.values())
        == dict(deadline=6, within_action=40, forecast=100, later_empty=49, limit=26, finish=23),
        "original stage counts",
    )
    check(sum(ceiling(r) for r in guarded.values()) == 3_213_760_224, "total reserve")
    check(sum(cost(r) for r in guarded.values()) == 683_173_484, "original guarded spend")
    check(sum(cost(r) for r in disabled.values()) == 3_180_627_217, "original unguarded spend")
    return guarded, disabled, blocked, targets, stages


def verification(entry, references, tapes):
    """Cross-check both recorded replay charges and the fresh-process checkpoint evidence."""
    row, fresh = entry["row"], entry["verification"]
    finish, key = row["finish_ms"], identity(row)
    evidence = Counter(
        jobs=1,
        pass_steps=row["ticks"],
        charged=cost(row),
        worker_cpu_us=row["cpu_us"],
        worker_wall_ms=row["wall_ms"],
        job_wall_ms=entry["wall_ms"],
    )
    check(entry["acquisition_verification_replay_ticks"] == (finish or 0), key, "acquisition replay")
    check(entry["acquisition_verifier_calls"] == int(finish is not None), key, "acquisition verification")
    if finish is None:
        check(fresh is None, key, "unexpected success verification")
        return evidence
    base = row["base_ms"]
    check(fresh["fresh_process_verified"] is True and fresh["verifier_calls"] == 1, key, "fresh verification")
    check(fresh["verification_replay_ticks"] == base + 2 * finish, key, "fresh replay cost")
    ref, actual = fresh["reference_crossings"], fresh["candidate_crossings"]
    check(len(ref) == len(actual), key, "mandatory checkpoint count")
    for values, bound in ((ref, base), (actual, finish)):
        check(
            values == sorted(values) and all(type(v) is int and 0 < v <= bound for v in values), key, "crossing times"
        )
    check(references.setdefault(key[0], ref) == ref, key, "source schedule changed")
    tape = (key[0], row["input_sha256"])
    check(tapes.setdefault(tape, (finish, actual)) == (finish, actual), key, "verified input changed outcome")
    check(bisect_right(actual, row["prefix_ticks"]) == row["playback_checkpoint"], key, "checkpoint at handoff")
    violations = [
        dict(checkpoint=i, frame=value, limit=ref[i] + 2000) for i, value in enumerate(actual) if value > ref[i] + 2000
    ]
    check(violations == fresh["strict_violations"], key, "strict timing exceptions")
    check(fresh["cpu_us"] >= 0 and fresh["wall_ms"] >= 0, key, "fresh timing")
    evidence.update(
        finishes=1,
        late_finishes=int(bool(violations)),
        acquisition_replay=finish,
        fresh_replay=base + 2 * finish,
        verifier_calls=2,
        fresh_cpu_us=fresh["cpu_us"],
        fresh_wall_ms=fresh["wall_ms"],
    )
    return evidence


def load_trials(original, blocked):
    """Check the two independently sealed stages and rebuild the complete four-pass panel."""
    trials = {key: [] for key in original}
    phases, hashes, references, tapes = {}, {}, {}, {}
    observers = {}
    anchors = ("b", "base_ms", "h", "mode", "control", "prefix_ticks", "prefix_sha256", "lock_sha256", "release")
    for phase, rounds in PHASES.items():
        data, checksum = read(OUT / phase / "results.json")
        hashes[phase] = checksum
        check(data["study"] == "restarts/" + phase and data["completed"] is True, phase, "incomplete ledger")
        check(is_hash(data["manifest_sha256"]), phase, "manifest")
        params = data["parameters"]
        check(params["plan_sha256"] == PLAN and params["max_workers"] == 8, phase, "study design")
        check(params["rounds"] == list(rounds), phase, "round order")
        check(
            params["original_sha256"] == ARCHIVE["release"] and params["comparator_sha256"] == ARCHIVE["deadline"],
            phase,
            "historical links",
        )
        streams = schedule(params["prior_labels"], original)
        check(digest(params["streams"]) == SCHEDULE_HASH, phase, "stream table or order")
        route = sorted(
            ((*key, w) for key, w in product(original, rounds)), key=lambda j: (-original[j[:4]]["ticks"], j)
        )
        check(params["total_reserve"] == sum(ceiling(original[j[:4]]) for j in route), phase, "phase reserve")
        evidence = Counter()
        for job, entry in zip(route, data["jobs"], strict=True):
            key, rnd = job[:4], job[4]
            old, r = original[key], entry["row"]
            check(entry["status"] == "completed" and tuple(entry["job"]) == job, job, "job missing or out of order")
            check(entry["wall_ms"] >= 0 and identity(r) == key and r["round"] == rnd == len(trials[key]), job, "labels")
            check(set(r) == set(old) | set(STATE) | {"round"}, job, "unexpected public fields")
            check(r["stream"] == streams[key[:3]][rnd], job, "incorrect proposal stream")
            check(all(r[n] == old[n] for n in anchors), job, "fixed assignment or handoff changed")
            check(all(is_hash(r[n]) for n in STATE[:3]), job, "handoff digests")
            check(
                -180 <= r["playback_heading_deg"] <= 180 and r["playback_checkpoint"] >= 0, job, "heading or progress"
            )
            state = tuple(r[n] for n in STATE)
            check(observers.setdefault(key, state) == state, job, "handoff changed across passes")
            if key in blocked:
                check(r["playback_checkpoint"] == blocked[key]["initial"]["cp"], job, "historical checkpoint")
            if rnd == 0:
                check(all(old[n] == r[n] for n in old if n not in {"cpu_us", "wall_ms"}), job, "repeat diverged")
            check_pass(r)
            evidence.update(verification(entry, references, tapes))
            trials[key].append(r)
        check(
            evidence["charged"] == evidence["pass_steps"] + evidence["acquisition_replay"] + evidence["fresh_replay"],
            phase,
            "verification totals",
        )
        names = dict(
            charged="all_steps",
            acquisition_replay="immediate_replay",
            fresh_replay="validation_replay",
            late_finishes="strict_violations",
            worker_cpu_us="cpu_us",
            worker_wall_ms="internal_wall_ms",
            job_wall_ms="job_ms",
            finishes="successes",
        )
        fields = (*names, "jobs", "pass_steps", "verifier_calls")
        phases[phase] = {names.get(f, f): evidence[f] for f in fields}
    for key, series in trials.items():
        hand = series[0]
        if key[0] in references:
            limits = [tick + 2000 for tick in references[key[0]]]
            cp = hand["playback_checkpoint"]
            check(0 <= cp <= len(limits), key, "checkpoint index")
            missed = cp < len(limits) and hand["prefix_ticks"] > limits[cp]
            check(missed == (hand["terminal"] == "deadline"), key, "playback deadline")
    return trials, hashes, phases


def stock_check(trials, hashes, required):
    """Cover the distinct output identities, including multiple transcript encodings."""
    path = OUT.parent / "stock-replay/restarts/results.json"
    if not required and not path.exists():
        return None
    data, checksum = read(path)
    check(data["completed"] is True and data["study"] == "stock-replay/restarts", "stock worker batch")
    params = data["parameters"]
    check(params["results"] == {"restarts/" + k: v for k, v in hashes.items()}, "stock worker input hashes")
    check(params["offsets"] == [0, -1, 1] and params["batch_size"] == 8, "stock offsets or batch size")
    counts = Counter(
        (r["track"], r["finish_ms"], r["input_sha256"])
        for series in trials.values()
        for r in series
        if r["finish_ms"] is not None
    )
    check(params["identities"] == len(counts) and params["successes"] == counts.total(), "stock identity inventory")
    jobs = []
    for t in TRACKS:
        keys = sorted(k for k in counts if k[0] == t)
        jobs.extend(((t, i // 8), keys[i : i + 8]) for i in range(0, len(keys), 8))
    check(params["schedule_sha256"] == digest(jobs), "stock order")
    variants = Counter()
    for (key, batch), row in zip(jobs, data["jobs"], strict=True):
        check(tuple(row["job"]) == key and row["status"] == "completed" and row["gjs"] == 18002, key, "stock job")
        check(row["requests"] == 3 * len(row["verdicts"]), key, "stock request count")
        order = []
        for reply in row["verdicts"]:
            k = key[0], reply["frame"], reply["input_sha256"]
            check(k in batch and reply["variant"] == variants[k] < counts[k], k, "encoding")
            check(
                reply["answers"] == [True, False, False] and all(type(b) is bool for b in reply["answers"]),
                k,
                "stock result",
            )
            variants[k] += 1
            order.append(k)
        check(order == sorted(order) and set(order) == set(batch), key, "incomplete stock verification")
    return dict(
        sha256=checksum,
        successes=counts.total(),
        identities=len(counts),
        encodings=variants.total(),
        requests=3 * variants.total(),
    )


def success(row):
    return row["finish_ms"] is not None


def acted(row):
    return row["end_frame"] > row["prefix_ticks"]


def gains(row, reference):
    return max(0, reference - row["finish_ms"]) if success(row) else 0


def paired(keys, current, previous):
    pairs = Counter((success(current[k]), success(previous[k])) for k in keys)
    return dict(
        both=pairs[True, True],
        first_only=pairs[True, False],
        second_only=pairs[False, True],
        neither=pairs[False, False],
    )


def outcomes(rows, targets):
    improvements = {}
    for i, name in enumerate(("T", "receiver", "best")):
        deltas = [gains(r, targets[k][i]) for k, r in rows.items()]
        improvements[name] = dict(count=sum(v > 0 for v in deltas), gain_ms=sum(deltas))
    return dict(
        n=len(rows),
        finishes=sum(map(success, rows.values())),
        acted=sum(map(acted, rows.values())),
        stages=dict(Counter(r["terminal"] for r in rows.values())),
        improvements=improvements,
    )


def replay(order, trials, rounds=(1, 2, 3), direct=True):
    """Run a separate account per track. The full reserve is debited before accessing any new result."""
    reserves = {k: ceiling(trials[k][0], direct) for k in order}
    balances = Counter()
    for k, b in reserves.items():
        balances[k[0]] += b
    total = balances.total()
    active = set(order)
    routes = {k: [] for k in order}
    waves = {}
    for wave, number in enumerate((0, *rounds)):
        considered = len(active)
        spent, entered, passed, improved, ms = 0, 0, 0, 0, 0
        for k in order:
            track = k[0]
            bound = reserves[k]
            if k not in active or balances[track] < bound:
                continue
            balances[track] -= bound
            check(number < len(trials[k]), k, "unobserved unguarded retry would be affordable")
            trial = trials[k][number]
            debit = cost(trial, direct)
            check(0 < debit <= bound, k, "charge exceeds reserve")
            balances[track] += bound - debit
            routes[k].append(number)
            entered += 1
            spent += debit
            if success(trial) or trial["terminal"] == "deadline":
                active.remove(k)
            if success(trial):
                passed += 1
                delta = gains(trial, trial["base_ms"])
                improved += delta > 0
                ms += delta
        waves[str(wave)] = dict(
            considered=considered,
            admitted=entered,
            skipped=considered - entered,
            charge=spent,
            remaining=balances.total(),
            finishes=passed,
            beat_T=improved,
            gain_ms=ms,
        )
    check(all(path and path[0] == 0 for path in routes.values()), "missing first attempt")
    check(sum(w["charge"] for w in waves.values()) + balances.total() == total, "budget identity")
    return total, balances.total(), waves, routes


def policy(keys, trials, targets):
    total, remaining, waves, routes = replay(keys, trials)
    last = {k: trials[k][seq[-1]] for k, seq in routes.items()}
    held = outcomes(last, targets)
    taken = [trials[k][i] for k in keys for i in routes[k]]
    check(held["finishes"] == sum(map(success, taken)), "retry after success")
    check(sum(map(cost, taken)) == total - remaining, "wrong selected work")
    affordable = sum(
        ceiling(r) - cost(r) >= ceiling(r)
        for r in (trials[k][0] for k in keys)
        if r["terminal"] not in ("deadline", "finish")
    )
    held.update(
        budget=total,
        unused=remaining,
        spent=total - remaining,
        calls=len(taken),
        pass_steps=sum(r["ticks"] for r in taken),
        waves=waves,
        affordable_with_no_sharing=affordable,
    )
    return held, last, routes


def compact(run):
    _, unused, waves, _ = run
    return dict(
        unused=unused,
        **{
            label: sum(w[field] for w in waves.values())
            for label, field in (("calls", "admitted"), ("finishes", "finishes"), ("gain_ms", "gain_ms"))
        },
    )


def vary(order, trials, disabled):
    allocations = []
    n = len(order)
    for direction, index in product((1, -1), range(n)):
        rotated = [order[(index + direction * j) % n] for j in range(n)]
        allocations.append(compact(replay(rotated, trials)))
    limits = {}
    for name in allocations[0]:
        values = [run[name] for run in allocations]
        limits[name] = dict(low=min(values), high=max(values))
    streams = {"".join(map(str, p)): compact(replay(order, trials, p)) for p in permutations((1, 2, 3))}
    guard = replay(order, trials, direct=False)
    off = replay(order, disabled, direct=False)
    check(guard[0] == off[0], "sensitivity budgets")
    simple = dict(budget=guard[0], guarded=compact(guard), unguarded=compact(off))
    return dict(visit_orders=2 * n, visit_range=limits, stream_orders=streams, pass_only=simple)


def panel(keys, trials, disabled, targets, stages):
    guarded, final, chosen = policy(keys, trials, targets)
    comparator, off, _ = policy(keys, disabled, targets)
    check(guarded["budget"] == comparator["budget"] and comparator["calls"] == len(keys), "comparator budget")
    streams = {}
    initial = {k: trials[k][0] for k in keys}
    for i in range(4):
        rows = {k: trials[k][i] for k in keys}
        streams[str(i)] = dict(
            **outcomes(rows, targets),
            charged=sum(map(cost, rows.values())),
            pass_steps=sum(r["ticks"] for r in rows.values()),
            paired=paired(keys, rows, initial),
        )
    wins = {k for k in keys if success(final[k]) and not success(initial[k])}
    screened = {k for k in keys if initial[k]["release"] and initial[k]["release"]["lag"] > 300}
    possible = {k for k in keys if any(map(success, trials[k]))}
    frequency = Counter(sum(map(success, trials[k])) for k in keys)
    groups = {}
    labels = dict(deadline="early", within_action="first_action", forecast="first_prediction")
    for name in sorted(set(stages.values())):
        subset = {k for k in keys if stages[k] == name}
        groups[labels.get(name, name)] = dict(
            n=len(subset),
            new_actions=sum(any(map(acted, trials[k][1:])) for k in subset),
            policy_tried=sum(len(chosen[k]) > 1 for k in subset),
            policy_finish=sum(success(final[k]) for k in subset),
            policy_rescued=len(subset & wins),
            retries=sum(len(chosen[k]) - 1 for k in subset),
            fresh_finish_any=sum(any(map(success, trials[k][1:])) for k in subset),
            ceiling=len(subset & possible),
            missed=sum(not success(final[k]) for k in subset & possible),
        )
    discordance = paired(keys, final, off)
    check(discordance["first_only"] == len(wins) and discordance["second_only"] == 0, "wrong policy transitions")
    return dict(
        n=len(keys),
        policy=guarded,
        comparator=comparator,
        paired=discordance,
        streams=streams,
        stages=groups,
        finish_frequency={str(i): frequency[i] for i in range(5)},
        ceiling=len(possible),
        missed=len(possible) - guarded["finishes"],
        lag=dict(denied=len(screened), rescued=len(wins & screened), possible=len(screened & possible)),
        distinct_rescued_prefixes=len({(k[0], initial[k]["prefix_sha256"]) for k in wins}),
        distinct_rescued_pairs=len({k[:3] for k in wins}),
        by_direction={a: paired((k for k in keys if k[-1] == a), final, initial) for a in ARMS},
    ), [dict(job=list(k), rounds=chosen[k], finish_ms=final[k]["finish_ms"]) for k in keys]


def evaluate(trials, unguarded, targets, stages):
    """Evaluate all visit orders and permutations without transferring funds across tracks."""
    disabled = {k: [r] for k, r in unguarded.items()}
    ordered = sorted(trials, key=lambda k: (*k[:3], k[-1] == "once"))
    total, selected_passes = panel(ordered, trials, disabled, targets, stages)
    layouts = {}
    for track in TRACKS:
        group = [k for k in ordered if k[0] == track]
        info, _ = panel(group, trials, disabled, targets, stages)
        minimum = min(ceiling(unguarded[k]) for k in group if not success(unguarded[k]))
        check(info["comparator"]["unused"] < minimum, track, "available unguarded second reserve")
        info["unguarded_minimum_reserve"] = minimum
        info["sensitivity"] = vary(group, trials, disabled)
        layouts[track] = info
    for policy_name, field in product(("policy", "comparator"), ("calls", "finishes", "budget", "spent", "unused")):
        check(sum(x[policy_name][field] for x in layouts.values()) == total[policy_name][field], "cross-layout pooling")
    variants = [t["sensitivity"] for t in layouts.values()]
    total["sensitivity"] = dict(
        independent_visit_extremes={
            side: sum(v["visit_range"]["finishes"][side] for v in variants) for side in ("low", "high")
        },
        same_stream_order={
            k: sum(v["stream_orders"][k]["finishes"] for v in variants) for k in variants[0]["stream_orders"]
        },
        pass_only_finishes=sum(v["pass_only"]["guarded"]["finishes"] for v in variants),
        pass_only_budget=sum(v["pass_only"]["budget"] for v in variants),
    )
    return total, layouts, selected_passes


def verify(require_stock=False):
    original, unguarded, blocked, targets, stages = history()
    trials, hashes, phases = load_trials(original, blocked)
    stock = stock_check(trials, hashes, require_stock)
    total, tracks, selected_passes = evaluate(trials, unguarded, targets, stages)
    check(total["lag"]["denied"] == 158 and total["policy"]["budget"] == 3_213_760_224, "screen or reserve")
    check(total["policy"]["waves"]["0"]["finishes"] == 23, "round zero outcomes")
    return dict(sha256=hashes, acquisition=phases, overall=total, tracks=tracks, selected=selected_passes, stock=stock)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-stock", action="store_true", help="also require a completed stock worker audit")
    try:
        print(json.dumps(verify(parser.parse_args().require_stock), indent=2, sort_keys=True))
    except (ValueError, FileNotFoundError, KeyError, IndexError, TypeError) as exc:
        raise SystemExit(f"Restart audit failed or incomplete — {exc}") from exc
