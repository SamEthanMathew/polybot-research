"""Independent public audit of the starting-guide trace diagnostic.

verify() reads only the completed reduced ledgers and returns JSON-ready data.
counts contains case counts, path equality counts (including empty paths),
and old_three_, old_one_, one_three_ handoff equalities. Exposed excludes the
raw state digest. Input in a handoff is the played prefix. finish_input and
verification count agreements only among paired finishes. outcome includes
terminal, end frame, finish time, final digest and verification, excluding
process timings. differences gives the job and failed comparisons, including
raw record changes. Valid differing observations never stop the audit.
The fixed stream determines draw counts independently of the trajectory.
Broken draw schedules and inconsistent cost or proof records are invalid.

work separates old costs, both diagnostic workers, explicit success checks
and their sum charged (excluding old). terminals and region_ends are histograms.
groups lists histories repeated within any condition by track, frame and applied
input. Each old/three/one map gives n cases and distinct digest counts, grouped
independently. sha256 identifies the inputs. No simulator or acquisition imports.
"""

import hashlib
import json
import math
import re
from bisect import bisect_right
from collections import Counter, defaultdict
from functools import cache
from itertools import product, zip_longest

from acg_report_io import DOC, OUT, json_text, require, sha

ROOT = OUT / "layouts"
PHASE = "trace-control"
PLAN = "8f2f9403edc1f76982ebb505ef2b4ce0990d5cb713e17247c062d39017f76270"
HASH = {
    "generation": "03b3bd1039aa8607d1770c0d90fbf3c7099c2c5f7872dd0e3a2b300fcb9fd548",
    "qualification": "51fd1e8b46a8db4073129d7ea505a19841ef1afb6cef4cf58cc29745a771d475",
    "recovery": "03d95a3cb0bdbbae178616dc76bbbdd57146d973f4a026c29c28195b6ad6d3cd",
    "blocks": "4b7e038b280a99e2b3bcb5705d9ad0bd7a2f657515fd7459aa0c88648162e84b",
}
ARMS = ("standard", "once")
ORDERS = ("OO", "OB", "BO", "BB")
REGIONS = ("header", "fields", "tail", "numeric")
HAND = "frame checkpoint early finished_during_playback heading_deg input_sha256 position_sha256 state_sha256".split()
KEYS = "track replicate receiver order".split()
FIXED = "b stream base_ms limit_ms guide_sha256 checkpoint_limits prefix_sha256 lock_sha256".split()
COMMON = {*KEYS, *FIXED, "traces", "reference_ticks", "handoff", "regions", "ticks"}
SEARCH = set("draws path terminal end_frame finish_ms input_sha256 verified".split())
PROOF = "candidate_crossings reference_crossings strict_violations".split()
ENTRY = set("job status wall_ms three row verification charged_ticks".split()) | {
    "acquisition_verifier_calls",
    "acquisition_verification_replay_ticks",
}
TOTAL, MAX = 3_296_343_088, 13_801_385


def digest(x):
    return isinstance(x, str) and re.fullmatch("[0-9a-f]{64}", x) is not None


def integers(*values):
    return all(type(v) is int and v >= 0 for v in values)


def public(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), "duplicate JSON field")
    require(not data.keys() & {"recording", "keys", "tape", "controls", "trackData"}, "unreduced field")
    return data


def load(name):
    raw = (ROOT / name / "results.json").read_bytes()
    identity = hashlib.sha256(raw).hexdigest()
    require(name == PHASE or identity == HASH[name], f"changed parent {name}")
    data = json.loads(raw, object_pairs_hook=public)
    require(data["study"] == "layouts/" + name and data["completed"] is True, "wrong phase or incomplete")
    require(digest(data["manifest_sha256"]), "invalid manifest digest")
    return data, identity


def reserve(r):
    stop, limit = r["b"] + 8000, r["limit_ms"]
    return 9 * limit + 2 * stop + 517_000 * math.ceil((limit - stop) / 1000)


def sources():
    """Map ordered job keys to the original entry and pre-cut receiver crossings."""
    gen, qual, intact, mixed = [load(name)[0] for name in HASH]
    arms = {tuple(e["job"]): e for e in gen["jobs"]}
    streams = {(x["track"], x["replicate"]): x["recovery"] for x in gen["parameters"]["streams"]}
    pairs = {tuple(e["job"]): e["qualification"] for e in qual["jobs"] if e["qualification"]["eligible"]}
    ordered = sorted(pairs, key=lambda p: (-pairs[p]["base_ms"], p))
    schedule = [(*p, a, o) for p, a, o in product(ordered, ARMS, ORDERS)]
    old = {}
    for e in intact["jobs"] + mixed["jobs"]:
        r = e["row"]
        if r["guide"] != "source" or r["h"] != 8000:
            continue
        p = r["track"], r["replicate"]
        a = r["receiver"]
        order = r["order"] if r["mode"] == "mixed" else {"own": "OO", "exchange": "BB"}[r["mode"]]
        job = *p, a, order
        require(job not in old and e["status"] == "completed", "duplicate or missing control")
        q, arm = pairs[p], arms[*p, a]
        ref = arm["verification"]
        require(r["base_ms"] == q["base_ms"] == r["limit_ms"] - 300 and r["b"] == q["b"], "cut or clock")
        require(r["checkpoint_limits"] == [c + 2000 for c in ref["reference_crossings"]], "starting checkpoints")
        require(r["stream"] == streams[p] and r["guide_sha256"] == arm["row"]["source_sha256"], "stream or guide")
        require(r["prefix_sha256"] == q["geometry"]["cut"][a]["prefix_sha256"], "receiver prefix")
        require(r["reference_ticks"] == r["base_ms"] + sum(arms[*p, v]["row"]["finish_ms"] for v in ARMS), "traces")
        donors = [a if c == "O" else ARMS[1 - ARMS.index(a)] for c in order]
        if donors[0] == donors[1]:
            require(r["lock_sha256"] == q["geometry"]["windows"]["8000"][donors[0]], "intact controls")
        else:
            blocks = [r["source_blocks_sha256"][d][i] for i, d in enumerate(donors)]
            require(r["block_donors"] == donors and r["block_sha256"] == blocks, "mixed controls")
        old[job] = e, [c for c in ref["candidate_crossings"] if c <= r["b"]]
    require(len(schedule) == 432 and set(schedule) == old.keys(), "incomplete original grid")
    return {job: old[job] for job in schedule}


def parameters():
    return dict(
        plan_sha256=PLAN,
        parent_sha256={k: HASH[k] for k in ("recovery", "blocks")},
        qualification_sha256=HASH["qualification"],
        cap=20_000_000,
        max_workers=4,
        max_steps=MAX,
        total_reserve=TOTAL,
    )


@cache
def draw_totals(seed, limit):
    """Count Pulse uniforms only, including skipped decisions. No controls or physics."""
    used = 0
    mask = 2**32 - 1

    def draw():
        nonlocal used
        used += 1
        x = (seed + used * 0x6D2B79F5) & mask
        x = (x ^ (x >> 15)) * (x | 1) & mask
        x ^= (x + (x ^ (x >> 7)) * (x | 61)) & mask
        return (x ^ (x >> 14)) / (mask + 1)

    counts = [0]
    for _ in range(0, limit, 1000):
        for _ in range(128):
            u, n = draw(), 1
            mass = cumulative = math.exp(-0.5)
            while cumulative < u:
                mass *= 0.5 / n
                cumulative += mass
                n += 1
            for _ in range(n):
                phase = 0.5 < draw() <= 0.7
                used += 4 + phase
        counts.append(used)
    return counts


def handoff(r, old, traces):
    require(r.keys() == (COMMON if traces == 3 else COMMON | SEARCH), "wrong replay schema")
    require(
        integers(
            *(r[k] for k in ("replicate", "traces", "reference_ticks", "ticks", "stream", "b", "limit_ms", "base_ms")),
            *r["checkpoint_limits"],
        ),
        "integer metadata",
    )
    require(r["traces"] == traces and all(r[k] == old[k] for k in FIXED), "assignment changed")
    expected = old["reference_ticks"] if traces == 3 else old["base_ms"]
    require(r["reference_ticks"] == expected, "reference work")
    h, region = r["handoff"], r["regions"]
    require(h.keys() == set(HAND), "handoff fields")
    require(all(digest(h[x]) for x in HAND if x.endswith("_sha256")), "handoff digest")
    f, cp, done = h["frame"], h["checkpoint"], h["finished_during_playback"]
    limits, stop = r["checkpoint_limits"], r["b"] + 8000
    require(type(f) is int and r["b"] <= f <= stop and type(cp) is int and 0 <= cp <= len(limits), "handoff time")
    heading = h["heading_deg"]
    require(type(done) is bool and type(heading) in (float, int) and math.isfinite(heading), "finish flag or heading")
    expired = not done and cp < len(limits) and f > limits[cp]
    require(h["early"] is expired and (f == limits[cp] + 1 if expired else done or f == stop), "playback guard")
    require(not done or cp == len(limits), "unfinished checkpoints")
    names = {x + "_sha256" for x in REGIONS}
    require(region.keys() == names | {"size", "end", "header_matches_id"}, "region schema")
    require(all(digest(region[k]) for k in names) and type(region["header_matches_id"]) is bool, "region digest or ID")
    # Only the total length is public. Impulses use 4 bytes and contacts 24 each.
    extra = region["end"] - 112 - 3 * done
    require(integers(region["size"], extra) and region["end"] <= region["size"] == 227 and extra % 4 == 0, "field span")
    if region["end"] == region["size"]:
        require(region["tail_sha256"] == hashlib.sha256(b"").hexdigest(), "empty tail")
    ticks = expected + f + sum(d["steps"] for d in r.get("path", []))
    require(r["ticks"] == ticks, "worker steps")


def search(e, prior):
    r, v = e["row"], e["verification"]
    h, path, limit, stop = r["handoff"], r["path"], r["limit_ms"], r["b"] + 8000
    f, end, reason = h["frame"], r["end_frame"], r["terminal"]
    require(type(end) is int and f <= end <= limit and isinstance(path, list), "search end")
    require(bool(path) == (not h["early"] and not h["finished_during_playback"]), "playback exit")
    require((reason == "deadline") == h["early"], "deadline")
    draws = draw_totals(r["stream"], limit)
    require(integers(r["draws"]) and r["draws"] == draws[stop // 1000], "skipped draws")
    for i, step in enumerate(path):
        at = stop + 1000 * i
        require(step.keys() == {"a", "steps", "index", "draws"} and all(type(x) is int for x in step.values()), "step")
        require(step["a"] == at < limit and step["draws"] == draws[at // 1000 + 1] < 100_000, "decision schedule")
        moved = min(1000, end - at)
        require(moved >= 0 and (0 <= step["index"] <= 128 if moved else step["index"] == -1), "winner")
        require(129 <= step["steps"] - moved <= 129 * min(4000, limit - at), "rollout steps")
    if not path:
        require(end == f and reason == ("deadline" if h["early"] else "finish"), "playback terminal")
        require(h["early"] or r["input_sha256"] == h["input_sha256"], "playback finish digest")
    elif reason == "no_candidate":
        require(end == path[-1]["a"], "empty pool")
    else:
        require(reason == "finish" or (reason == "limit" and end == limit), "terminal reason")
        require(path[-1]["a"] < end <= path[-1]["a"] + 1000, "last commitment")
    won = reason == "finish"
    require(r["finish_ms"] == (end if won else None) and r["verified"] is (True if won else None), "finish status")
    require(e["acquisition_verifier_calls"] == int(won), "acquisition calls")
    require(e["acquisition_verification_replay_ticks"] == (end if won else 0), "acquisition replay")
    if not won:
        require(v is None and r["input_sha256"] is None, "proof on failure")
        return 0
    require(digest(r["input_sha256"]) and v and v["fresh_process_verified"] is True, "finish proof")
    require(
        v.keys()
        == {*PROOF, "fresh_process_verified", "verification_replay_ticks", "verifier_calls", "cpu_us", "wall_ms"},
        "verification schema",
    )
    require(
        integers(r["finish_ms"], v["cpu_us"], v["wall_ms"], v["verification_replay_ticks"], v["verifier_calls"]),
        "verification metadata",
    )
    require(v["verification_replay_ticks"] == r["base_ms"] + 2 * end and v["verifier_calls"] == 1, "fresh replay")
    crossings, limits = v["candidate_crossings"], r["checkpoint_limits"]
    require([t + 2000 for t in v["reference_crossings"]] == limits and len(crossings) == len(limits), "checkpoints")
    require(all(type(t) is int and 0 < t <= end for t in crossings) and crossings == sorted(crossings), "crossings")
    require(
        crossings[: bisect_right(crossings, r["b"])] == prior and bisect_right(crossings, f) == h["checkpoint"],
        "checkpoint history",
    )
    late = [dict(checkpoint=i, frame=t, limit=limits[i]) for i, t in enumerate(crossings) if t > limits[i]]
    require(v["strict_violations"] == late, "strict crossing audit")
    return r["base_ms"] + 3 * end


def compare(job, old, entry, counts):
    a, b, c = old["row"], entry["three"], entry["row"]
    different = []

    def equal(name, ok):
        counts[name] += int(ok)
        if not ok:
            different.append(name)

    for tag, x, y in (("old_three_", a, b), ("old_one_", a, c), ("one_three_", c, b)):
        h, j = x["handoff"], y["handoff"]
        equal(tag + "handoff", h == j)
        equal(tag + "exposed", all(h[k] == j[k] for k in HAND if k != "state_sha256"))
        for k in HAND:
            equal(tag + k.removesuffix("_sha256"), h[k] == j[k])
    for k in ("size", "end", *(x + "_sha256" for x in REGIONS)):
        equal("one_three_" + k.removesuffix("_sha256"), b["regions"][k] == c["regions"][k])
    for tag, row in (("one", c), ("three", b)):
        equal(tag + "_header_matches_id", row["regions"]["header_matches_id"])
    for k in ("draws", "path", "terminal", "end_frame", "finish_ms"):
        equal(k, a[k] == c[k])
    for k in ("a", "index", "steps", "draws"):
        equal("path_" + k, [d[k] for d in a["path"]] == [d[k] for d in c["path"]])
    for tag, row in (("old", a), ("one", c)):
        counts[tag + "_decisions"] += len(row["path"])
        counts[tag + "_finish"] += int(row["finish_ms"] is not None)
    both = bool(old["verification"] and entry["verification"])
    counts["paired_finish"] += int(both)
    proof = all(old["verification"][k] == entry["verification"][k] for k in PROOF) if both else True
    if both:
        equal("finish_input", a["input_sha256"] == c["input_sha256"])
        equal("verification", proof)
        for k in PROOF:
            equal("matched_" + k, old["verification"][k] == entry["verification"][k])
    result = proof and all(a[k] == c[k] for k in ("terminal", "end_frame", "finish_ms", "input_sha256"))
    equal("outcome", result)
    equal("decisions_and_outcome", result and a["path"] == c["path"] and a["draws"] == c["draws"])
    if different:
        changes = [i for i, (x, y) in enumerate(zip_longest(a["path"], c["path"])) if x != y]
        return dict(job=list(job), fields=different, changed_decisions=changes)


def repeated(histories):
    groups = []
    for (track, frame, identity), records in sorted(histories.items()):
        if max(map(len, records.values())) < 2:
            continue
        group = dict(track=track, frame=frame, input_sha256=identity)
        for tag in ("old", "three", "one"):
            rows = records[tag]
            names = ("state", "position") + (() if tag == "old" else REGIONS)
            group[tag] = dict(n=len(rows), **{k: len({r[k + "_sha256"] for r in rows}) for k in names})
        groups.append(group)
    return groups


def audit(data, old):
    """Evaluate an in-memory projection. No reading of the new ledger here."""
    require(data.keys() == {"study", "completed", "manifest_sha256", "parameters", "jobs"}, "ledger schema")
    require(data["completed"] is True and data["study"] == "layouts/" + PHASE, "unfinished or wrong study")
    require(digest(data["manifest_sha256"]) and data["parameters"] == parameters(), "plan or linkage")
    require([tuple(e["job"]) for e in data["jobs"]] == list(old) and len(old) == 432, "job schedule")
    counts, work, differences = Counter(cases=len(old)), Counter(), []
    terminals = {"old": Counter(), "one": Counter()}
    ends = {"one": Counter(), "three": Counter()}
    histories = defaultdict(lambda: defaultdict(list))
    for job, e in zip(old, data["jobs"], strict=True):
        control, prior = old[job]
        try:
            require(e.keys() == ENTRY and e["status"] == "completed", "job schema or status")
            require(
                integers(
                    e["job"][1],
                    e["wall_ms"],
                    e["charged_ticks"],
                    e["acquisition_verifier_calls"],
                    e["acquisition_verification_replay_ticks"],
                ),
                "job metadata",
            )
            a, b, c = control["row"], e["three"], e["row"]
            for r, n in ((b, 3), (c, 1)):
                require(tuple(r[k] for k in KEYS) == job, "job label")
                handoff(r, a, n)
            replay = search(e, prior)
            bound = reserve(a)
            require(b["ticks"] + c["ticks"] + replay == e["charged_ticks"] <= bound < 20_000_000, "charged steps")
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            raise ValueError(f"{job} {exc}") from exc
        if change := compare(job, control, e, counts):
            differences.append(change)
        for tag, r in (("old", a), ("three", b), ("one", c)):
            h = r["handoff"]
            histories[job[0], h["frame"], h["input_sha256"]][tag].append(h | r.get("regions", {}))
            work[tag] += r["ticks"]
            work[tag + "_reference"] += r["reference_ticks"]
            work[tag + "_playback"] += h["frame"]
            if tag != "three":
                terminals[tag][r["terminal"]] += 1
                work[tag + "_search"] += sum(step["steps"] for step in r["path"])
            if tag != "old":
                ends[tag][str(r["regions"]["end"])] += 1
        work.update(replay=replay, verifier_calls=2 * int(bool(replay)), charged=e["charged_ticks"], reserve=bound)
        work["max_reserve"] = max(bound, work["max_reserve"])
        counts["late_crossings"] += len(e["verification"]["strict_violations"]) if replay else 0
    require(work["reserve"] == TOTAL and work["max_reserve"] == MAX, "reserve totals")
    return dict(
        counts=dict(counts),
        work=dict(work),
        terminals=terminals,
        region_ends=ends,
        groups=repeated(histories),
        differences=differences,
    )


def verify():
    require(sha(DOC / "layouts/trace-control-plan.md") == PLAN, "changed trace-control plan")
    old = sources()
    data, identity = load(PHASE)
    receipt = ROOT / PHASE / "receipt.json"
    if receipt.is_file():
        meta = json.loads(receipt.read_bytes(), object_pairs_hook=public)
        schedule = hashlib.sha256(json.dumps(list(old), separators=(",", ":")).encode()).hexdigest()
        require(
            meta["phase"] == data["study"]
            and meta["manifest_sha256"] == data["manifest_sha256"]
            and meta["result_sha256"] == identity
            and meta["schedule_sha256"] == schedule
            and meta["completed_jobs"] == len(old)
            and meta["plan_sha256"] == PLAN,
            "receipt linkage",
        )
    return dict(sha256={**HASH, PHASE: identity, "plan": PLAN}, **audit(data, old))


if __name__ == "__main__":
    print(json_text(verify()), end="")
