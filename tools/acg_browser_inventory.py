"""Reconstruct the schedule of native Chrome playback requests from reduced records."""

from __future__ import annotations

from collections import Counter, defaultdict

import acg_browser_worker as browser
import acg_stock_replays as stock
from acg_report_io import DOC, HISTORY, OUT, read, require, sha

GROUPS = ("history", *stock.SOURCES, "extension")
PLAN = DOC / "browser/protocol.md"
BRIDGE = {"reference": 49815, "generated": 49723, "neutral": 49723}
RUNTIME = ("runtime", "runtime_cuts", "runtime_clock", "runtime_deadline")
BATCH = 20
OFFSETS = (0, -1, 1)
PLAYWRIGHT = "1.64.1"


def historical():
    # Keep the TAS sources independent of the grouping used for study outputs.
    sources = {}
    files = []
    for dataset in RUNTIME:
        file = HISTORY / (dataset + ".json")
        files.append(file)
        for r in read(file)["results"]:
            code = r["id"]
            if code.startswith("tas/"):
                _, t, i, offset = code.split("/")
                key = f"tas/{t}/{i}"
                require(r["accepted"] == (offset == "0"), "unexpected earlier TAS check")
            else:
                t, f, h = code.split("/")
                require(len(h) == 64 and int(f) > 1 and r["accepted"] is True, "unexpected historical output")
                key = code
            require(sources.setdefault(key, r["encoding"]) == r["encoding"], "historic variants differ")
    require(len(sources) == 2587 + 37, "historical inventory")
    return sources, files


def inventory(group):
    files = []
    labels = {}
    if group == "history":
        old, files = historical()
        meta = OUT.parent / "acg-audit/replay.json"
        files.append(meta)
        for t, items in sorted(read(meta)["tracks"].items()):
            for i, v in enumerate(items["tas"]):
                label = f"tas/{t}/{i}"
                require(label in old, "missing TAS record")
                labels[label] = (t, v["frames"])
        for k in old:
            if not k.startswith("tas/"):
                t, f, _ = k.split("/")
                labels[k] = (t, int(f))
        require(set(labels) == set(old), "incorrect historical jobs")
        for name, frame in BRIDGE.items():
            labels["bridge/" + name] = ("summer-5", frame)
    else:
        folder = "extension-tail/validation" if group == "extension" else "stock-replay/" + group
        ledger = OUT / folder / "results.json"
        files.append(ledger)
        data = read(ledger)
        require(data["completed"], "unfinished earlier stock group")
        for item in data["jobs"]:
            job = item["job"]
            if group == "extension" and job[0] != "stock":
                continue
            t = job[1] if group == "extension" else job[0]
            for v in item["verdicts"]:
                require(v["answers"] == [True, False, False], "unexpected stock responses")
                frame = v["frame"]
                label = identifier(t, frame, v["input_sha256"], v.get("variant", 0))
                require(label not in labels, "duplicate group identity")
                labels[label] = (t, frame)
    tasks = defaultdict(list)
    for label, (t, frame) in sorted(labels.items()):
        tasks[t].append((label, frame))
    jobs = {
        (t, j // BATCH): rows[j : j + BATCH] for t, rows in sorted(tasks.items()) for j in range(0, len(rows), BATCH)
    }
    if not jobs:
        jobs[("empty", 0)] = []
    params = dict(
        plan_sha256=sha(PLAN),
        max_workers=2,
        chrome=browser.VERSION,
        playwright=PLAYWRIGHT,
        batch=BATCH,
        offsets=list(OFFSETS),
        schedule_sha256=stock.hash_list(list(jobs.items())),
        source_results={p.stem: sha(p) for p in files},
        encodings=len(labels),
    )
    return labels, jobs, params, files


def identifier(t, f, d, i):
    return f"{t}/{f}/{d}/{i}"


def validate(keys, payload):
    require(
        set(payload) == {"chrome", "assets", "ready", "restricted", "elapsed_ms", "answers"},
        "unrecognized browser fields",
    )
    require(
        len(payload["answers"]) == len(keys) * 3 and all(type(a) is bool for a in payload["answers"]),
        "missing Boolean responses",
    )
    if keys:
        require(
            payload["chrome"] == browser.VERSION and payload["ready"] is True and payload["restricted"] is True,
            "wrong runtime or startup test",
        )
        require(
            payload["assets"] == ["", *browser.ASSETS] and payload["elapsed_ms"] > 0,
            "unexpected assets or elapsed time",
        )
    else:
        require(
            payload == dict(chrome=None, assets=[], ready=False, restricted=False, elapsed_ms=0, answers=[]),
            "nonempty response record",
        )
    # Never retry a negative answer. Preserve every typed response in the reduced ledger.
    return dict(payload, identifiers=[k for k, _ in keys])


def verify_group(group):
    labels, jobs, params, _ = inventory(group)
    target = OUT / "browser" / group / "results.json"
    a = read(target)
    require(a["study"] == "browser/" + group and a["completed"] and a["parameters"] == params, "browser parameters")
    require([tuple(e["job"]) for e in a["jobs"]] == list(jobs), "browser schedule")
    totals = Counter()
    mismatches = []
    for e in a["jobs"]:
        job = tuple(e["job"])
        require(e["status"] == "completed" and e["wall_ms"] >= 0, "browser status")
        result = {k: v for k, v in e.items() if k not in ("job", "status", "wall_ms")}
        data = validate(jobs[job], {k: v for k, v in result.items() if k != "identifiers"})
        require(data == result, "browser response identities")
        totals["worker_ms"] += data["elapsed_ms"]
        totals["workers"] += int(bool(job[0] != "empty"))
        for i, key in enumerate(data["identifiers"]):
            tape = data["answers"][3 * i : 3 * i + 3]
            for offset, verdict in zip(OFFSETS, tape, strict=True):
                totals["accepted" if offset == 0 else "offset_accepts"] += int(verdict)
                if verdict != (offset == 0):
                    mismatches.append(dict(id=key, offset=offset, answered=verdict))
    n = len(labels)
    return dict(
        encodings=n,
        requests=3 * n,
        accepted=totals["accepted"],
        offset_rejected=2 * n - totals["offset_accepts"],
        mismatches=mismatches,
        workers=totals["workers"],
        worker_ms=totals["worker_ms"],
        sha256=sha(target),
    )
