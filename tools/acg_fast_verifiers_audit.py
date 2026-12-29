"""Numerical audit of offline GJS and Chrome checks on the faster starting laps.

Reconstruct every successful source label and decoded input identity from the
three completed public ledgers. The recorded encoding hashes split repeated
identities into byte variants. Only the private audit can recompute those
hashes. A typed disagreement stays visible in mismatches. Neither the game
nor a browser is imported here.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/research/acg-followup/fast"
PLAN = ROOT / "docs/research/acg-followup/fast/protocol.md"
PLAN_SHA = "1f98e4bec46a47f1ffa6dddc573362ae266d696c389d99d8bc72de0e1d7c3df0"
# Alphabetical table of [fastest, slowest] times from the earlier replay audit.
REFERENCE_SHA = "84d05d8da1f448c0ed4ad70c0ee19dadc2b7e7728e0d1f9dc1d2374c0968a34d"
PHASE = "fast/verify"
PARENTS = ("generation", "qualification", "play")
TRACKS = (
    "desert-1",
    "desert-2",
    "desert-4",
    "desert-5",
    "summer-1",
    "summer-2",
    "summer-3",
    "summer-5",
    "summer-6",
    "summer-7",
    "winter-2",
    "winter-3",
    "winter-4",
    "winter-5",
)
PAIRS = tuple(product(TRACKS, range(8)))
ARMS = ("standard", "once")
ORDERS = ("OO", "OB", "BO", "BB")
BATCH = 8
OFFSETS = (0, -1, 1)
CHROME = "151.0.7922.34"
PLAYWRIGHT = "1.64.1"
GJS = 18002
ASSETS = ["", "simulation_worker.bundle.js", "lib/polytrack_physics.js", "polytrack_physics.wasm"]
RUNTIMES = ("gjs", "browser")
TIMEOUT = 300
MAX_WORKERS = 2


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint(obj):
    raw = json.dumps(obj, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def is_digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def public_object(fields):
    out = dict(fields)
    require(len(out) == len(fields), "duplicate JSON key")
    require(
        not set(out).intersection(
            {"recording", "recordings", "controls", "tape", "keys", "trackData", "cutoff_recording"}
        ),
        "private field in numerical ledger",
    )
    return out


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=public_object)


def header(data, phase):
    require(data["study"] == "fast/" + phase and data["completed"] is True, "wrong or unfinished ledger")
    require(
        is_digest(data["manifest_sha256"]) and data["parameters"]["plan_sha256"] == PLAN_SHA,
        "wrong study plan or missing manifest",
    )
    require(all(e["status"] == "completed" for e in data["jobs"]), "unfinished row")


def sources(folder=OUT):
    require(sha(PLAN) == PLAN_SHA, "faster reference plan changed")
    ledgers, hashes = {}, {}
    for name in PARENTS:
        if name == "play" and not any(e["qualification"]["eligible"] for e in ledgers["qualification"]["jobs"]):
            break
        path = folder / name / "results.json"
        item = read(path)
        header(item, name)
        if name == "generation":
            require(fingerprint(item["parameters"]["references"]) == REFERENCE_SHA, "wrong reference table")
        ledgers[name] = item
        hashes[name] = sha(path)
        for prior in hashes.keys() - {name}:
            field = prior + "_sha256"
            require(item["parameters"][field] == hashes[prior], "changed upstream results")
    return ledgers, hashes


def slots(phase, index, job):
    """Stable source locators, including each of the four whole continuation attempts."""
    root = f"{phase}/{index}"
    if phase == "qualification":
        for j, record in enumerate(job["qualification"]["full"]):
            yield f"{root}/{j}", record
    else:
        yield root, job


def check_saved(entry, high):
    row, fresh = entry["row"], entry["verification"]
    frame, base = row["finish_ms"], row["base_ms"]
    success = frame is not None
    require(row["terminal"] in ("finish", "deadline", "limit", "no_candidate"), "unknown outcome")
    require(success == (row["terminal"] == "finish") == (fresh is not None), "inconsistent success metadata")
    require(row["verified"] is (True if success else None), "wrong verification flag")
    require(entry["acquisition_verifier_calls"] == int(success), "acquisition verifier count")
    require(entry["acquisition_verification_replay_ticks"] == (frame or 0), "immediate replay charge")
    if not success:
        require(row["input_sha256"] is None, "unexpected failed input")
        return
    require(type(frame) is int and 1 < frame <= high and is_digest(row["input_sha256"]), "invalid finish identity")
    require(fresh["fresh_process_verified"] is True and fresh["verifier_calls"] == 1, "missing fresh verification")
    require(fresh["verification_replay_ticks"] == base + 2 * frame, "wrong fresh replay charge")
    require(row.get("end_frame", frame) == frame, "incorrect finish frame")
    source, actual = fresh["reference_crossings"], fresh["candidate_crossings"]
    for times, end in ((source, base), (actual, frame)):
        require(times == sorted(times) and all(type(t) is int and 0 < t <= end for t in times), "crossing timing")
    late = [
        dict(checkpoint=i, frame=f, limit=t + 2000)
        for i, (f, t) in enumerate(zip(actual, source, strict=True))
        if f > t + 2000
    ]
    require(fresh["strict_violations"] == late, "inconsistent strict crossing audit")


def successful(ledgers, pairs=PAIRS):
    """Map source occurrences to (layout, claimed finish, decoded input digest)."""
    labels, generated = {}, {}
    for name, data in ledgers.items():
        require(name in PARENTS, "unrecognized source")
        header(data, name)
    gen = ledgers["generation"]
    expected = {(*p, r) for p, r in product(pairs, ARMS)}
    references = gen["parameters"]["references"]
    for i, entry in enumerate(gen["jobs"]):
        key = tuple(entry["job"])
        require(key in expected and key not in generated, "duplicate or unexpected generation job")
        row = entry["row"]
        track, rep, _ = key
        require((row["track"], row["replicate"], row["arm"]) == key, "wrong generation labels")
        base = references[track][0]
        require(row["base_ms"] == base and 1 < base < references[track][1], "wrong fastest starting time")
        check_saved(entry, base + 300)
        generated[track, rep, key[2]] = entry
        if row["finish_ms"] is not None:
            labels[f"generation/{i}"] = (track, row["finish_ms"], row["input_sha256"])
    require(set(generated) == expected, "missing generation jobs")

    eligible, seen = set(), set()
    for i, entry in enumerate(ledgers["qualification"]["jobs"]):
        key = tuple(entry["job"])
        q = entry["qualification"]
        require(key in pairs and key not in seen and key == (q["track"], q["replicate"]), "wrong qualification key")
        seen.add(key)
        track, rep = key
        base = references[track][0]
        arms = [generated[*key, a] for a in ARMS]
        first = arms[0]["row"]["first_split"]
        require(first == arms[1]["row"]["first_split"] and q["base_ms"] == base, "wrong split or reference")
        cut = first + 1000 if first is not None else None
        require(q["b"] == cut, "cut tick")
        ok = cut is not None and all(
            v["row"]["verified"] and not v["verification"]["strict_violations"] and v["row"]["finish_ms"] > cut + 8000
            for v in arms
        )
        require(q["eligible"] is ok and len(q["full"]) == 4 * int(ok), "incorrect qualification coverage")
        if not ok:
            continue
        eligible.add(key)
        conditions = set()
        for label, item in slots("qualification", i, entry):
            r = item["row"]
            a, b = r["receiver"], r["donor"]
            require((r["track"], r["replicate"], r["base_ms"]) == (track, rep, base), "wrong continuation source")
            require(a in ARMS and b in ARMS and (a, b) not in conditions, "invalid whole combination")
            conditions.add((a, b))
            check_saved(item, base + 2000)
            if a == b:
                own = generated[*key, a]["row"]
                require(
                    (r["finish_ms"], r["input_sha256"]) == (own["finish_ms"], own["input_sha256"]),
                    "own replay differs from generation",
                )
            if r["finish_ms"] is not None:
                labels[label] = (track, r["finish_ms"], r["input_sha256"])
    require(seen == set(pairs), "incomplete qualifications")
    expected = {(*p, r, o) for p, r, o in product(eligible, ARMS, ORDERS)}
    observed = set()
    if eligible:
        require("play" in ledgers, "missing four-assignment ledger")
    for i, entry in enumerate(ledgers.get("play", {}).get("jobs", [])):
        key, row = tuple(entry["job"]), entry["row"]
        require(key in expected and key not in observed, "unexpected play assignment")
        observed.add(key)
        require(tuple(row[k] for k in ("track", "replicate", "receiver", "order")) == key, "wrong play labels")
        base = references[key[0]][0]
        require(row["base_ms"] == base and row["guide"] == "source" and row["h"] == 8000, "wrong play condition")
        check_saved(entry, base + 300)
        if row["finish_ms"] is not None:
            labels[f"play/{i}"] = (key[0], row["finish_ms"], row["input_sha256"])
    require(expected == observed, "missing play attempts")
    return labels


def batches(labels, encoded):
    """Each exact encoding is replayed once on each layout, at three targets."""
    require(set(encoded) == set(labels), "source label coverage")
    groups, unique = defaultdict(list), {}
    for name, (track, frame, digest) in sorted(labels.items()):
        identity = encoded[name]
        require(is_digest(identity), "missing encoding digest")
        require(unique.setdefault((track, identity), (frame, digest)) == (frame, digest), "encoding has two meanings")
        groups[track, frame, digest, identity].append(name)
    tracks = defaultdict(list)
    for (t, f, d, e), names in sorted(groups.items()):
        tracks[t].append(dict(frame=f, input_sha256=d, encoding_sha256=e, labels=names))
    schedule = {
        (t, i // BATCH): records[i : i + BATCH] for t, records in tracks.items() for i in range(0, len(records), BATCH)
    }
    return schedule or {("empty", 0): []}


def parameters(hashes, labels, bundles):
    count = sum(map(len, bundles.values()))
    require(count <= len(labels) <= 1568 and len(bundles) <= 196, "unexpected verifier reserve")
    return dict(
        plan_sha256=PLAN_SHA,
        results=hashes,
        max_workers=MAX_WORKERS,
        batch=BATCH,
        offsets=list(OFFSETS),
        timeout_seconds=TIMEOUT,
        chrome=CHROME,
        playwright=PLAYWRIGHT,
        gjs=GJS,
        labels=len(labels),
        distinct=len(set(labels.values())),
        encodings=count,
        inventory_sha256=fingerprint(list(bundles.items())),
    )


def empty():
    return dict(
        gjs=dict(version=None, elapsed_ms=0, answers=[]),
        browser=dict(chrome=None, assets=[], ready=False, restricted=False, elapsed_ms=0, answers=[]),
    )


def checked(items, data):
    """Malformed replies fail. Every typed answer is kept, including unexpected ones."""
    require(set(data) == set(RUNTIMES), "wrong verifier fields")
    g, b = data["gjs"], data["browser"]
    require(set(g) == {"version", "elapsed_ms", "answers"}, "unexpected GJS fields")
    require(set(b) == {"chrome", "ready", "assets", "restricted", "elapsed_ms", "answers"}, "unexpected browser fields")
    if not items:
        require(data == empty(), "unexpected responses for an empty inventory")
    else:
        require(g["version"] == GJS, "wrong GJS version")
        require(
            b["chrome"] == CHROME and b["ready"] is True and b["restricted"] is True, "browser isolation or startup"
        )
        require(b["assets"] == ASSETS, "browser used unexpected assets")
    for runtime in (g, b):
        require(
            type(runtime["elapsed_ms"]) is int and (runtime["elapsed_ms"] > 0 if items else runtime["elapsed_ms"] == 0),
            "invalid runtime timer",
        )
        answers = runtime["answers"]
        require(
            type(answers) is list
            and len(answers) == len(items) * len(OFFSETS)
            and all(type(v) is bool for v in answers),
            "invalid verifier responses",
        )
    return dict(**data, ids=[item["labels"][0] for item in items], encodings=items)


def verify_responses(data, labels, hashes):
    """Reconstruct schedule, exact coverage, request order and both verdict tables."""
    header(data, "verify")
    encoded = {}
    for entry in data["jobs"]:
        for item in entry["encodings"]:
            require(
                set(item) == {"frame", "input_sha256", "encoding_sha256", "labels"} and item["labels"],
                "encoding fields or source labels",
            )
            for name in item["labels"]:
                require(name in labels and name not in encoded, "missing or duplicated source label")
                encoded[name] = item["encoding_sha256"]
    schedule = batches(labels, encoded)
    params = parameters(hashes, labels, schedule)
    require(data["parameters"] == params, "changed parent, encoding inventory or runtime configuration")
    require(len(data["jobs"]) == len(schedule), "incorrect batch count")
    mismatches = []
    totals = {backend: [0] * len(OFFSETS) for backend in RUNTIMES}
    elapsed = Counter()
    nominal = 0
    for (job, items), entry in zip(schedule.items(), data["jobs"], strict=True):
        require(
            entry["job"] == list(job) and type(entry["wall_ms"]) is int and entry["wall_ms"] >= 0, "batch order or time"
        )
        expected = checked(items, {k: entry[k] for k in RUNTIMES})
        require(
            entry == dict(job=list(job), status="completed", wall_ms=entry["wall_ms"], **expected), "batch identity"
        )
        elapsed["coordinator"] += entry["wall_ms"]
        for backend in RUNTIMES:
            elapsed[backend] += entry[backend]["elapsed_ms"]
            for i, value in enumerate(entry[backend]["answers"]):
                j, slot = divmod(i, len(OFFSETS))
                totals[backend][slot] += int(value)
                if value is not (OFFSETS[slot] == 0):
                    mismatches.append(dict(backend=backend, id=entry["ids"][j], offset=OFFSETS[slot], accepted=value))
        nominal += sum(item["frame"] + offset for item in items for offset in OFFSETS)
    require(2 * nominal <= 260_563_968, "nominal target bound exceeded")
    counts = Counter(name.split("/")[0] for name in labels)
    return dict(
        total=len(labels),
        distinct=params["distinct"],
        encodings=params["encodings"],
        by_phase={k: counts[k] for k in PARENTS},
        batches=len(schedule),
        offsets=list(OFFSETS),
        requests_per_runtime=len(OFFSETS) * params["encodings"],
        nominal_ticks_per_runtime=nominal,
        responses=totals,
        mismatches=mismatches,
        elapsed_ms=dict(elapsed),
    )


def verify():
    ledgers, hashes = sources()
    labels = successful(ledgers)
    return verify_responses(read(OUT / "verify/results.json"), labels, hashes)


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True, indent=2))
