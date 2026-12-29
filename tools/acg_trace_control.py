"""Offline reproducibility check. Repeat every starting-guide eight-second assignment."""

import argparse
import math
import os
import re
from collections import Counter
from pathlib import Path

import acg_fixed_runs as x
import acg_layout_generate as gen
import acg_layout_qualify as qual

PHASE = "layouts/trace-control"
PLAN = gen.PLAN.with_name("trace-control-plan.md")
WORKER = x.ROOT / "tools/acg_trace_control.mjs"
PARENTS = {
    "recovery": "03d95a3cb0bdbbae178616dc76bbbdd57146d973f4a026c29c28195b6ad6d3cd",
    "blocks": "4b7e038b280a99e2b3bcb5705d9ad0bd7a2f657515fd7459aa0c88648162e84b",
}
KEYS = ("track", "replicate", "receiver", "order")
ORDERS = ("OO", "OB", "BO", "BB")


def reserve(pair):
    stop, limit = pair["b"] + 8000, pair["base_ms"] + 300
    assert stop < limit
    return 9 * limit + 2 * stop + math.ceil((limit - stop) / 1000) * 517000


def prepare():
    assert x.sha(PLAN) == "8f2f9403edc1f76982ebb505ef2b4ce0990d5cb713e17247c062d39017f76270"
    prior, inputs, arms, streams = qual.prepare()
    ledger = gen.check_private(prior, lambda j, d: qual.validate(j, d, arms), qual.audit)
    pairs = {tuple(e["job"]): e["qualification"] for e in ledger["jobs"] if e["qualification"]["eligible"]}
    ordered = sorted(pairs, key=lambda p: (-pairs[p]["base_ms"], p))
    jobs = [(*p, a, k) for p in ordered for a in gen.ARMS for k in ORDERS]
    assert len(jobs) == 432
    files = [
        *prior.manifest["files"],
        prior.plan,
        prior.ledger,
        prior.target,
        Path(__file__),
        PLAN,
        WORKER,
        WORKER.with_name("acg_finish_record.mjs"),
        x.ROOT / "tests/test_acg_trace_control.mjs",
    ]
    seen = set()
    for phase, digest in PARENTS.items():
        path = x.OUT / "layouts" / phase / "results.json"
        files.append(path)
        assert x.sha(path) == digest
        for e in x.read(path)["jobs"]:
            r = e["row"]
            if r["h"] != 8000 or r["guide"] != "source":
                continue
            order = r["order"] if phase == "blocks" else {"own": "OO", "exchange": "BB"}[r["mode"]]
            p = r["track"], r["replicate"]
            key = (*p, r["receiver"], order)
            assert key not in seen and r["b"] == pairs[p]["b"] and r["stream"] == streams[p]["recovery"]
            seen.add(key)
    assert set(jobs) == seen
    bounds = [reserve(pairs[j[:2]]) for j in jobs]
    assert sum(bounds) == 3296343088 and max(bounds) == 13801385 < gen.CAP
    manifest = x.make_manifest(
        PHASE,
        jobs,
        files,
        plan_sha256=x.sha(PLAN),
        parent_sha256=PARENTS,
        qualification_sha256=x.sha(prior.target),
        cap=gen.CAP,
        max_workers=4,
        max_steps=max(bounds),
        total_reserve=sum(bounds),
    )
    return x.FixedStudy(PHASE, manifest), inputs, streams, pairs, arms


def measure(task):
    three = x.node(WORKER, dict(task, traces=3), timeout=300)
    one = x.node(WORKER, dict(task, traces=1), timeout=5400)
    return dict(three=three, row=one, verification=gen.verify_recording(one))


def validate(job, data, streams, pairs, arms):
    p = job[:2]
    pair = pairs[p]
    b, T = pair["b"], pair["base_ms"]
    limit, stop = T + 300, b + 8000
    three, r = data["three"], data["row"]
    assert set(data) == {"three", "row", "verification"}
    for n, rec in ((3, three), (1, r)):
        assert tuple(rec[k] for k in KEYS) == job and rec["traces"] == n
        assert rec["stream"] == streams[p]["recovery"] and rec["base_ms"] == T
        assert rec["b"] == b and rec["limit_ms"] == limit
        expected = T if n == 1 else T + sum(arms[*p, a]["row"]["finish_ms"] for a in gen.ARMS)
        assert rec["reference_ticks"] == expected
        assert rec["guide_sha256"] == arms[*p, "standard"]["row"]["source_sha256"]
        assert rec["prefix_sha256"] == pair["geometry"]["cut"][job[2]]["prefix_sha256"]
        region, hand = rec["regions"], rec["handoff"]
        assert 112 <= region["end"] <= region["size"] and type(region["header_matches_id"]) is bool
        assert b <= hand["frame"] <= stop and (
            hand["frame"] == stop or hand["early"] or hand["finished_during_playback"]
        )
        for name in ("header", "fields", "tail", "numeric"):
            assert re.fullmatch("[0-9a-f]{64}", region[name + "_sha256"])
        ticks = expected + hand["frame"]
        if n == 1:
            path = rec["path"]
            assert (not path) == (hand["early"] or hand["finished_during_playback"])
            assert (rec["terminal"] == "deadline") == hand["early"]
            assert rec["terminal"] in {"finish", "limit", "no_candidate", "deadline"}
            draws = rec["draws"]
            for i, step in enumerate(path):
                assert step["a"] == stop + 1000 * i < limit
                assert 0 < step["steps"] <= 517000 and 0 < draws < step["draws"] < 100000
                assert -1 <= step["index"] <= 128
                ticks += step["steps"]
                draws = step["draws"]
        assert rec["ticks"] == ticks
    verified = gen.verified(r, data["verification"], limit)
    extra = T + 3 * r["finish_ms"] if r["finish_ms"] is not None else 0
    total = r["ticks"] + three["ticks"] + extra
    assert total <= reserve(pair)
    return dict(three=three, **verified, charged_ticks=total)


def audit(entries):
    assert len(entries) == 432 and len({tuple(e["job"]) for e in entries}) == 432
    assert sum(e["charged_ticks"] for e in entries) <= 3296343088


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "seal", "run", "audit"])
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    os.chdir(x.ROOT)
    study, inputs, streams, pairs, arms = prepare()

    def acquire(job):
        task = dict(zip(KEYS, job, strict=True))
        p = job[:2]
        task.update(b=pairs[p]["b"], stream=streams[p]["recovery"], pair={k: e["row"] for k, e in inputs(p).items()})
        return measure(task)

    def check(job, data):
        return validate(job, data, streams, pairs, arms)

    if args.action == "check":
        print("Jobs", len(study.jobs), "inputs", len(study.manifest["files"]), "prior studies verified.")
    elif args.action == "seal":
        study.seal()
    elif args.action == "run":
        study.run(acquire, check, audit, workers=args.workers)
    else:
        out = gen.check_private(study, check, audit)
        print("Verified", len(out["jobs"]), "jobs.", Counter(e["row"]["terminal"] for e in out["jobs"]))


if __name__ == "__main__":
    main()
