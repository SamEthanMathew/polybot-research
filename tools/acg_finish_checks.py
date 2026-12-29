"""Read-only numerical checks for the completion-first extension on additional tracks."""

from __future__ import annotations

import hashlib
import re
from functools import lru_cache
from math import ceil

from acg_factorial_audit import pulse_counts
from acg_report_io import DOC, OUT, read, require, sha
from acg_tail_verify import check_endpoint

PHASE = "layouts/finish"
FOLDER = OUT / PHASE
PARENT = OUT / "layouts/recovery/results.json"
PLAN = DOC / "layouts/finish-plan.md"
INTENT = OUT / "layouts/finish-intent.json"
BRANCHES = ("aligned", "standard", "extra")
EMPTY = ("no-timeouts",)
COUNTS = lru_cache(maxsize=300)(pulse_counts)


def is_hash(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[a-f0-9]{64}", value))


def schedule():
    require(__debug__, "Run checks in standard Python mode")
    require(sha(INTENT) == "cc60593e5f13d047f6053b5e1562a883026dfbad62dd03b7b1bb26ff6e4bc2b8", "finish intent")
    require(read(INTENT)["plan_sha256"] == sha(PLAN), "finish plan")
    doc = read(PARENT)
    require(doc["study"] == "layouts/recovery" and doc["completed"], "recovery incomplete")
    require(doc["parameters"]["finish_intent_sha256"] == sha(INTENT), "intent missing in recovery")
    data = {}
    for x in doc["jobs"]:
        job, r = tuple(x["job"]), x["row"]
        selected = r["guide"] == "source" and r["terminal"] == "limit"
        require(x["status"] == "completed" and ("cutoff" in r) == selected, "recorded wrong set of timeouts")
        if selected:
            require(job[-1] == "source" and job not in data and not x["verification"], "invalid selected row")
            require(r["path"] and r["path"][-1]["index"] >= 0 and r["finish_ms"] is None, "wrong ending")
            data[job] = r
    return data or {EMPTY: None}


def policy_gate(crossings, limits):
    return len(limits) == len(crossings) and all(t <= bound for t, bound in zip(crossings, limits, strict=True))


def check(job, prior, row):
    if job == EMPTY:
        require(prior is None and row == {"empty": True}, "invalid empty marker")
        return
    require(job == tuple(prior[k] for k in ("track", "replicate", "receiver", "mode", "h", "guide")), "identity")
    t = prior["base_ms"]
    L, U = t + 300, t + 2000
    cut = prior["cutoff"]
    s = row["saved"]
    require(t == row["T"] and L == prior["end_frame"] == cut["frame"] == s["frame"], "changed old time")
    require(s["input_sha256"] == cut["input_sha256"] and is_hash(s["input_sha256"]), "cut inputs")
    require(row["fields"] == cut["fields_sha256"] and is_hash(row["fields"]), "fields at L")
    require(s["finished"] is cut["finished"] is False, "old finish")
    require(
        all(is_hash(v) for v in [row["heap"], s["state_sha256"], cut["state_sha256"], cut["recording_sha256"]]),
        "unknown state",
    )
    for k in ("input_sha256", "frame", "checkpoint"):
        require(row["handoff"][k] == prior["handoff"][k], "handoff differs")
    require(
        is_hash(row["handoff"]["state_sha256"])
        and is_hash(row["handoff"]["fields_sha256"])
        and row["handoff"]["finished"] is False
        and row["handoff"]["fields_sha256"] == cut["handoff_fields_sha256"],
        "fields at handoff",
    )
    require(row["setup"] == t + L and row["worker_ms"] > 0 and row["cpu_us"] > 0, "setup")
    limits = prior["checkpoint_limits"]
    cross = row["crossings"]
    require(
        row["handoff"]["frame"] == prior["b"] + prior["h"]
        and row["handoff"]["checkpoint"] == sum(f <= row["handoff"]["frame"] for f in cross),
        "handoff crossing time",
    )
    require(s["checkpoint"] == cut["checkpoint"] == len(cross) <= len(limits), "checkpoint count")
    require(cross == sorted(cross) and all(1 <= v <= L for v in cross), "checkpoint times")
    require(row["gate"] is policy_gate(cross, limits), "wrong checkpoint screen")
    require(prior["stream"] == row["seed"] and row["draws"] == prior["path"][-1]["draws"], "stream")
    costs = row["setup"]
    for branch in BRANCHES:
        r = row[branch]
        if r is None:
            require(branch == "extra" and row["aligned"]["endpoint"]["finished"], "missing action")
            continue
        end, replay = r["endpoint"], r["verification"]
        require(is_hash(r["recording_sha256"]) and replay["cutoff_sha256"] == s["input_sha256"], "wrong recorded path")
        check_endpoint(end, replay, t, s)
        require(replay["reference_crossings"] == [q - 2000 for q in limits], "wrong guide")
        require([f for f in replay["crossings"] if f <= L] == cross, "history changed")
        costs += r["ticks"]
    require(row["ticks"] == costs, "total steps")
    a, z, v = (row[k] for k in BRANCHES)
    require(a["ticks"] == a["endpoint"]["frame"] - L <= 1700, "aligned work")
    require(a["endpoint"] == z["first_unedited"], "unedited candidate")
    path = z["path"]
    require(len(path) in (1, 2), "number of decisions")
    n = ceil(L / 1000)
    counts = COUNTS(prior["stream"], n + 2)
    require(row["draws"] == counts[n], "draw origin")
    work = 0
    for i, d in enumerate(path):
        start = L + i * 1000
        require(d["a"] == start and d["draws"] == counts[n + i + 1], "decision index")
        require(0 <= d["index"] <= 128 and 0 < d["rollout"] <= 129 * (U - start), "slot bounds")
        require(d["commit"] == min(1000, z["endpoint"]["frame"] - start) > 0, "commit bounds")
        work += d["commit"] + d["rollout"]
    require(z["endpoint"]["frame"] == L + sum(d["commit"] for d in path), "Standard endpoint")
    require(z["ticks"] == work <= 311300, "Standard work")
    if a["endpoint"]["finished"] and a["ticks"] <= 1000:
        require(
            z["endpoint"]["finished"] and z["endpoint"]["frame"] <= a["endpoint"]["frame"], "first action lost finish"
        )
    require((v is None) == a["endpoint"]["finished"], "failed to stop after aligned finish")
    if v is not None:
        d = path[0]
        require(v["first"] == d and is_hash(v["first_sha256"]), "first decision changed")
        require(v["direct"] == v["endpoint"]["frame"] - L - d["commit"] and 0 <= v["direct"] <= 700, "direct time")
        require(v["ticks"] == d["rollout"] + d["commit"] + v["direct"] <= 221000, "single-pass charge")
        if len(path) == 1 or path[-1]["index"] == 0:
            require(z["endpoint"] == v["endpoint"], "unedited action mismatch")
        if v["endpoint"]["finished"]:
            require(
                z["endpoint"]["finished"] and z["endpoint"]["frame"] <= v["endpoint"]["frame"],
                "finish in second slot 0",
            )


def verify():
    jobs = schedule()
    ledger = read(FOLDER / "results.json")
    require(ledger["completed"] and ledger["study"] == PHASE, "incomplete tail comparison")
    params = ledger["parameters"]
    require(
        params["intent_sha256"] == sha(INTENT)
        and params["max_workers"] == 4
        and params["timeouts"] == len(set(jobs) - {EMPTY}),
        "wrong late study",
    )
    require(params["parent_sha256"] == sha(PARENT) and params["plan_sha256"] == sha(PLAN), "wrong source or plan")
    out = {}
    for (job, prior), e in zip(jobs.items(), ledger["jobs"], strict=True):
        require(tuple(e["job"]) == job and e["status"] == "completed", "extension job")
        check(job, prior, e["row"])
        if job != EMPTY:
            out[job] = e["row"]
    return out


def reduced(job, prior, data):
    if job == EMPTY:
        check(job, prior, data)
        return {"row": data}
    row = data.copy()
    for name in BRANCHES:
        if row[name] is not None:
            trial = row[name].copy()
            tape = trial.pop("recording")
            require(hashlib.sha256(tape.encode()).hexdigest() == trial["recording_sha256"], "encoding")
            row[name] = trial
    check(job, prior, row)
    return dict(row=row)
