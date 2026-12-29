"""Decide whether a search should be skipped using only pre-search scores.
The extra panel's decisions are bound into its recovery manifest.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from acg_report_io import DOC, OUT, ROOT, json_text, read, require, sha

FOLDER = OUT / "layouts"
PLAN = DOC / "layouts/screen-plan.md"
INTENT = FOLDER / "screen-intent.json"
PRED = FOLDER / "prediction/results.json"
QUAL = FOLDER / "qualification/results.json"
FLAGS = FOLDER / "screen-flags.json"
ORDER = ("standard", "once")
BOUND = 300
RULES = ("lag", "score", "rank")


def identifiers(job):
    """The key has either a seed and worker or an additional-panel replicate."""
    track, *labels, receiver, mode, h = job
    require(
        len(labels) in (1, 2) and receiver in ORDER and mode in ("own", "exchange") and h in (3000, 8000),
        "unknown handoff",
    )
    return (track, mode, h), (*labels, ORDER.index(receiver))


def compute(inputs):
    """Return flags and tie diagnostics for unrounded, outcome-free inputs."""
    flags = {}
    available = defaultdict(list)
    for job, obs in inputs.items():
        group, priority = identifiers(job)
        if obs is None:
            flags[job] = dict(reached=False, lag=False, score=False, rank=False, boundary_tie=False)
            continue
        lag, score = obs
        require(type(lag) is int and -4000 <= lag <= 4000 and lag <= score < float("inf"), "invalid alignment terms")
        available[group].append((-score, priority, job))
        flags[job] = dict(reached=True, lag=lag > BOUND, score=score > BOUND, rank=False, boundary_tie=False)
    for chunk in available.values():
        records = sorted(chunk)
        k = sum(flags[j]["lag"] for _, _, j in records)
        tie = records[k - 1][0] if 0 < k < len(records) and records[k - 1][0] == records[k][0] else None
        for index, (neg, _, job) in enumerate(records):
            f = flags[job]
            f["rank"] = index < k
            f["boundary_tie"] = neg == tie
            require(not (f["rank"] or f["lag"]) or f["score"], "non-nested absolute screens")
        require(k == sum(flags[j]["rank"] for _, _, j in records), "different rejection counts")
    return flags


def additional():
    """Read the standalone predictor and timing record. No recovery results."""
    intent = read(INTENT)
    require(sha(INTENT) == "c069cf3ccb89d1ceeb620840665631355e6d17605b263141c4be86e28a2aa148", "plan intent")
    require(
        intent["plan_sha256"] == sha(PLAN) and intent["choice_intent_sha256"] == sha(FOLDER / "choice-intent.json"),
        "changed plan or reference choice commitment",
    )
    require(not any(intent[p + "_started"] for p in ["qualification", "prediction", "recovery"]), "late intent")
    require(0 < intent["generation_completed"] < 144, "timing relative to generation")
    doc = read(PRED)
    require(doc["completed"] and doc["study"] == "layouts/prediction", "unfinished handoff measurements")
    require(doc["parameters"]["qualification_sha256"] == sha(QUAL), "predictor parent")
    jobs = {}
    for e in doc["jobs"]:
        job = tuple(e["job"])
        require(job not in jobs and e["status"] == "completed", "duplicate or missing job")
        p = e["row"]
        require(job == tuple(p[k] for k in ("track", "replicate", "receiver", "mode", "h")), "predictor key")
        c = p["choice"]
        require(
            (c is None) == (p["handoff"]["early"] or p["handoff"]["finished_during_playback"]),
            "invalid pre-handoff label",
        )
        s = c["scores"]["source"] if c else None
        jobs[job] = (s["lag"], s["value"]) if s else None
    flags = compute(jobs)
    require(len(flags) == len(doc["jobs"]) and len(flags) % 8 == 0, "incomplete cells")
    return dict(
        intent_sha256=sha(INTENT),
        plan_sha256=sha(PLAN),
        prediction_sha256=sha(PRED),
        rule_sha256=sha(ROOT / "tools/acg_screen_flags.py"),
        cutoff_ms=BOUND,
        rows=[dict(job=list(j), **flags[j]) for j in jobs],
    )


def confirm():
    expected = additional()
    require(FLAGS.read_bytes() == json_text(expected).encode(), "screen flag file changed")
    return {tuple(r["job"]): {k: v for k, v in r.items() if k != "job"} for r in expected["rows"]}


def freeze():
    # Exclusive creation before the recovery manifest is written.
    local = ROOT / "runs/research/acg-followup/layouts"
    require(not (local / "recovery/manifest.json").exists(), "already sealed recovery")
    intent = read(INTENT)
    require(intent["generation_manifest"] == sha(local / "generation/manifest.json"), "generation manifest")
    t = datetime.fromisoformat(intent["recorded_utc"])
    require(t < datetime.fromisoformat(read(local / "qualification/dispatch.json")["started"]), "late plan")
    ledger = read(local / "prediction/dispatch.json")
    require(ledger["completed"] and ledger["result_sha256"] == sha(PRED), "unverified predictor")
    result = additional()
    if not FLAGS.exists():
        with FLAGS.open("xb") as f:
            f.write(json_text(result).encode())
    return confirm()


if __name__ == "__main__":
    flags = freeze()
    print("Bound", len(flags), "pre-search assignments to", sha(FLAGS))
