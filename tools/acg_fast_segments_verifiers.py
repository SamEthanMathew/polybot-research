"""Check each new Fresh four-block finish in offline GJS and Chrome, including repeats.

Before dispatch, check inventories the closed acquisition. After dispatch, check
and verify() use only the reduced ledgers and plan. Only run invokes the game.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import threading
from collections import defaultdict
from itertools import product
from pathlib import Path

if __package__:
    from . import acg_fast_verifiers_audit as base
else:
    import acg_fast_verifiers_audit as base

ROOT, require = base.ROOT, base.require
SOURCE = "fast/segments"
PHASE = "fast/verify-segments"
OUT = ROOT / "results/research/acg-followup"
RAW = ROOT / "runs/research/acg-followup" / SOURCE
PARENT = OUT / SOURCE / "results.json"
TARGET = OUT / PHASE / "results.json"
PLAN = ROOT / "docs/research/acg-followup/fast/segments-plan.md"
PLAN_SHA = "198ef591e7d060189f7744fa988b4e34fbe4f113725808296f44e12795796340"
SCHEDULE_SHA = "3ce683adfb88c09ea95b71342984d3ae2440e5e345e87fd62785a26bc7c8b9b3"
ANCHORS = {"AAAA", "AABB", "BBAA", "BBBB"}
ORDERS = sorted({"".join(x) for x in product("AB", repeat=4)} - ANCHORS)
KEYS = ("track", "replicate", "receiver", "order")
ROWS = 69 * len(base.ARMS) * len(ORDERS)
CAP = 27_000_000


def header(data, phase):
    require(data.keys() == {"study", "manifest_sha256", "parameters", "completed", "jobs"}, "ledger fields")
    require(data["completed"] is True and data["study"] == phase, "wrong or unfinished phase")
    require(base.is_digest(data["manifest_sha256"]), "invalid manifest digest")
    require(data["parameters"]["plan_sha256"] == PLAN_SHA, "wrong segments plan")
    for entry in data["jobs"]:
        require(entry["status"] == "completed", "unfinished job")
        require(type(entry["wall_ms"]) is int and entry["wall_ms"] >= 0, "invalid job duration")


def successful(source):
    """Index every successful occurrence by its row number in the sealed schedule."""
    header(source, SOURCE)
    params = source["parameters"]
    require(params["guide"] == "source" and params["h"] == 8000 and params["block_ms"] == 2000, "wrong playback")
    require(params["orders"] == ORDERS and params["cap"] == CAP, "wrong acquisition design")
    schedule = [e["job"] for e in source["jobs"]]
    raw = (json.dumps(schedule, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    require(len(schedule) == ROWS and hashlib.sha256(raw).hexdigest() == SCHEDULE_SHA, "changed segments schedule")
    labels, by_pair = {}, {}
    for i, entry in enumerate(source["jobs"]):
        row = entry["row"]
        require(type(row["replicate"]) is int and [row[k] for k in KEYS] == entry["job"], "wrong assignment")
        track, rep, arm, order = entry["job"]
        require(track in base.TRACKS and arm in base.ARMS and order in ORDERS, "unexpected condition")
        require(row["guide"] == "source" and row["h"] == 8000 and row["mode"] == "mixed", "wrong study arm")
        require(row["cap"] == CAP and type(row["base_ms"]) is int, "invalid cap or base time")
        donors = ["standard" if c == "A" else "once" for c in order]
        require(row["block_donors"] == donors, "incorrect absolute suppliers")
        # Both recipients and all twelve new orders must use the same saved laps.
        pieces, halves, anchors = row["source_blocks_sha256"], row["source_halves_sha256"], row["anchors_sha256"]
        identity = (row["base_ms"], row["checkpoint_limits"], pieces, halves, anchors)
        require(by_pair.setdefault((track, rep), identity) == identity, "inconsistent pair inputs")
        require(anchors.keys() == ANCHORS and all(map(base.is_digest, anchors.values())), "incorrect original windows")
        for supplier in (*base.ARMS, "source"):
            for parts, n in ((pieces[supplier], 4), (halves[supplier], 2)):
                require(len(parts) == n and all(map(base.is_digest, parts)), "invalid source slices")
        blocks = [pieces[s][j] for j, s in enumerate(donors)]
        require(row["block_sha256"] == blocks, "changed assigned blocks")
        limit = row["base_ms"] + 300
        require(row["guide_ms"] == row["base_ms"] and row["limit_ms"] == limit, "wrong guide or deadline")
        require(row["handoff"]["early"] is (row["terminal"] == "deadline"), "incorrect playback exit")
        require(
            type(entry["acquisition_verification_replay_ticks"]) is int
            and type(entry["acquisition_verifier_calls"]) is int,
            "invalid acquisition charges",
        )
        base.check_saved(entry, limit)
        if row["finish_ms"] is not None:
            crossings = entry["verification"]["reference_crossings"]
            require([t + 2000 for t in crossings] == row["checkpoint_limits"], "incorrect replay reference")
            labels[f"segments/{i}"] = (track, row["finish_ms"], row["input_sha256"])
    return labels


def batches(labels):
    """One item per occurrence, in source order within each track."""
    tracks = defaultdict(list)
    for label, (track, frame, digest) in labels.items():
        tracks[track].append(dict(labels=[label], frame=frame, input_sha256=digest))
    jobs = {
        (track, i // base.BATCH): items[i : i + base.BATCH]
        for track, items in sorted(tracks.items())
        for i in range(0, len(items), base.BATCH)
    }
    return jobs or {("empty", 0): []}


def _private(source, parent_sha, labels, files):
    """Check all private rows against their reductions, including unsuccessful rows."""
    if __package__:
        from . import acg_fast_verifiers as local
    else:
        import acg_fast_verifiers as local

    manifest, dispatch = RAW / "manifest.json", RAW / "dispatch.json"
    status = json.loads(dispatch.read_bytes())
    require(status["completed"] is True and status["result_sha256"] == parent_sha, "unfinished or changed parent")
    raw = manifest.read_bytes()
    seal = hashlib.sha256(raw).hexdigest()
    require(seal == status["manifest_sha256"] == source["manifest_sha256"], "parent manifest digest")
    settings = json.loads(raw)
    require(settings["study"] == SOURCE and settings["parameters"] == source["parameters"], "parent settings")
    require(settings["schedule"] == [e["job"] for e in source["jobs"]], "parent schedule")
    files.extend((manifest, dispatch))
    by_label, tapes = {}, {}
    for i, (entry, task) in enumerate(zip(source["jobs"], status["jobs"], strict=True)):
        path = RAW / f"job-{i:04d}.json"
        raw = path.read_bytes()
        require(
            task["status"] == "completed" and task["private_sha256"] == hashlib.sha256(raw).hexdigest(),
            "parent job digest",
        )
        saved = json.loads(raw)
        require(saved["manifest_sha256"] == seal and saved["job"] == task["job"] == entry["job"], "parent row")
        require(
            task["wall_ms"] == entry["wall_ms"] and saved["data"].keys() == {"row", "verification"},
            "parent timing or private fields",
        )
        local.recover_tapes("segments", i, entry, saved["data"], labels, by_label, tapes)
        files.append(path)
    require(by_label.keys() == labels.keys(), "incomplete recording coverage")
    return by_label, tapes


def inventory(private=False):
    require(base.sha(PLAN) == PLAN_SHA, "changed segments plan")
    raw = PARENT.read_bytes()
    parent_sha = hashlib.sha256(raw).hexdigest()
    source = json.loads(raw, object_pairs_hook=base.public_object)
    labels = successful(source)
    jobs = batches(labels)
    params = dict(
        plan_sha256=PLAN_SHA,
        parent_sha256=parent_sha,
        max_workers=base.MAX_WORKERS,
        batch=base.BATCH,
        offsets=list(base.OFFSETS),
        timeout_seconds=base.TIMEOUT,
        chrome=base.CHROME,
        playwright=base.PLAYWRIGHT,
        gjs=base.GJS,
        labels=len(labels),
        distinct=len(set(labels.values())),
        inventory_sha256=base.fingerprint(list(jobs.items())),
    )
    files = [PLAN, PARENT]
    tapes = {}
    if private:
        by_label, tapes = _private(source, parent_sha, labels, files)
        for items in jobs.values():
            for item in items:
                item["encoding_sha256"] = by_label[item["labels"][0]]
    return jobs, tapes, files, params


def validate(items, data):
    # Exact encodings remain private. The reduced batch gives each occurrence ID.
    reduced = base.checked(items, data)
    del reduced["encodings"]
    return reduced


def verify():
    """Recompute coverage and offset acceptance counts using public data alone."""
    jobs, _, _, params = inventory()
    data = base.read(TARGET)
    header(data, PHASE)
    require(base.fingerprint(data["parameters"]) == base.fingerprint(params), "changed verifier inputs or settings")
    require(len(data["jobs"]) == len(jobs), "incorrect batch count")
    totals = {name: [0] * len(base.OFFSETS) for name in base.RUNTIMES}
    mismatches = []
    for (key, items), entry in zip(jobs.items(), data["jobs"], strict=True):
        replies = validate(items, {k: entry[k] for k in base.RUNTIMES})
        expected = dict(job=list(key), status="completed", wall_ms=entry["wall_ms"], **replies)
        require(base.fingerprint(entry) == base.fingerprint(expected), "wrong batch order or case labels")
        for backend in base.RUNTIMES:
            for i, value in enumerate(replies[backend]["answers"]):
                j, slot = divmod(i, len(base.OFFSETS))
                offset = base.OFFSETS[slot]
                totals[backend][slot] += int(value)
                if value is not (offset == 0):
                    mismatches.append(dict(backend=backend, id=replies["ids"][j], offset=offset, accepted=value))
    return dict(total=params["labels"], distinct=params["distinct"], responses=totals, mismatches=mismatches)


def prepare():
    if not __debug__:
        raise RuntimeError("Use Python without -O")
    if __package__:
        from . import acg_browser_worker as chrome
        from . import acg_fast_verifiers as local
        from . import acg_fixed_runs as fixed
    else:
        import acg_browser_worker as chrome
        import acg_fast_verifiers as local
        import acg_fixed_runs as fixed

    jobs, tapes, files, params = inventory(private=True)
    tracks = sorted({track for (track, _), items in jobs.items() if items})
    exe = None
    if tracks:
        exe, runtime = local.runtime_files(chrome, tracks)
        files.extend(runtime)
    files.extend(
        [
            Path(__file__),
            Path(base.__file__),
            Path(local.__file__),
            ROOT / "tests/test_acg_fast_segments_verifiers.py",
            ROOT / "tools/acg_layout_generate.py",
            ROOT / "docs/research/acg-followup/browser/protocol.md",
            ROOT / "docs/research/acg-followup/stock-replay/protocol.md",
            local.HARNESS,
            local.BROWSER,
            local.MESSAGES,
            *fixed.baseline_files(tracks),
        ]
    )
    study = fixed.FixedStudy(PHASE, fixed.make_manifest(PHASE, list(jobs), files, **params))
    isolated = threading.local()

    def acquire(job):
        if not jobs[job]:
            return base.empty()
        if not getattr(isolated, "ready", False):
            chrome.secure_network()
            isolated.ready = True
        return local.run_batch(job[0], local.requests(jobs[job], tapes), exe, chrome.CACHE)

    def check(job, data):
        return validate(jobs[job], data)

    def finish(entries):
        require([tuple(e["job"]) for e in entries] == list(jobs), "changed verifier schedule")

    return study, acquire, check, finish


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "seal", "run", "audit"))
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    os.chdir(ROOT)
    if args.action == "check" and not TARGET.exists():
        jobs, _, _, params = inventory(private=True)
        print(json.dumps(dict(batches=len(jobs), **params), sort_keys=True))
        return
    if args.action != "check":
        study, acquire, check, finish = prepare()
        if args.action == "seal":
            study.seal()
            return
        if args.action == "run":
            study.run(acquire, check, finish, workers=args.workers)
            if not TARGET.exists():
                return
        else:
            from acg_layout_generate import check_private

            check_private(study, check, finish)
    result = verify()
    print(json.dumps(result, sort_keys=True))
    if result["mismatches"]:
        raise SystemExit("Unexpected typed replies preserved for review")


if __name__ == "__main__":
    main()
