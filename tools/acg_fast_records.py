"""Original handoffs, then 1,000 common starting inputs for each repeated history."""

import argparse
import os
import re
from collections import Counter
from pathlib import Path

import acg_fast_trials as stage
import acg_fixed_runs as x
import acg_layout_generate as generation

PHASE = "fast/record-check"
PLAN = x.DOC / "fast/record-plan.md"
PLAN_SHA = "4726584b6031c15a9b0e0baa9ba7595ba50f2e7d556e364ab29f6510356a7901"
PLAY_SHA = "32d911671a49a8376ae71cd186b454044aca5b6d082f2eb1944f5e5e0554ca22"
WORKER = x.ROOT / "tools/acg_fast_records.mjs"


def history(entry):
    hand = entry["row"]["handoff"]
    return entry["job"][0], hand["frame"], hand["input_sha256"]


def prepare():
    assert x.sha(PLAN) == PLAN_SHA
    old = stage.prepare("play")
    records = old.finished()["jobs"]
    assert x.sha(old.study.target) == PLAY_SHA and len(records) == 552
    counts = Counter(history(e) for e in records)
    chosen = {tuple(e["job"]): e["row"] for e in records if counts[history(e)] > 1}
    assert len(counts) == 509 and list(counts.values()).count(1) == 496 and len(chosen) == 56
    assert all(j[2:] == ("standard", "OO") and r["handoff"]["frame"] == r["b"] + 8000 for j, r in chosen.items())
    bounds = [r["reference_ticks"] + r["b"] + 9000 for r in chosen.values()]
    assert sum(bounds) == 4685533 and max(bounds) == 159136
    files = [
        *old.study.manifest["files"],
        *stage.bind(old.study),
        Path(__file__),
        PLAN,
        WORKER,
        WORKER.with_name("acg_trace_control.mjs"),
        WORKER.with_name("acg_finish_record.mjs"),
    ]
    manifest = x.make_manifest(
        PHASE,
        list(chosen),
        files,
        plan_sha256=PLAN_SHA,
        parent_sha256=PLAY_SHA,
        total_reserve=sum(bounds),
        cap=max(bounds),
        max_workers=2,
    )
    return x.FixedStudy(PHASE, manifest), chosen, old


def validate(job, row, parent, arms):
    assert (row["track"], row["replicate"]) == job[:2] and row["b"] == parent["b"]
    assert row["lengths"] == dict(
        source=parent["base_ms"], **{k: arms[*job[:2], k]["row"]["finish_ms"] for k in stage.ARMS}
    )
    assert row["reference_ticks"] == parent["reference_ticks"] == sum(row["lengths"].values())
    h, r, f = row["handoff"], row["regions"], row["next"]
    assert h.keys() == parent["handoff"].keys() and row["b"] <= h["frame"] <= row["b"] + 8000
    assert 112 <= r["end"] <= r["size"] and isinstance(r["header_matches_id"], bool)
    for part in (h, r, f):
        for k, v in part.items():
            if k.endswith("_sha256"):
                assert re.fullmatch("[0-9a-f]{64}", v)
    assert 0 <= f["ticks"] <= 1000 and (f["finished"] or f["ticks"] == 1000)
    assert row["reserve"] == row["reference_ticks"] + row["b"] + 9000
    assert row["ticks"] == row["reference_ticks"] + h["frame"] + f["ticks"] <= row["reserve"]
    return dict(row=row)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["check", "seal", "run", "audit"])
    args = p.parse_args()
    os.chdir(x.ROOT)
    runner, selected, old = prepare()

    def acquire(job):
        pairs = {a: x.read(old.paths[*job[:2], a])["data"]["row"] for a in stage.ARMS}
        data = dict(track=job[0], replicate=job[1], b=selected[job]["b"], pair=pairs)
        return x.node(WORKER, data, timeout=300)

    def check(job, data):
        return validate(job, data, selected[job], old.arms)

    def audit(rows):
        assert [tuple(e["job"]) for e in rows] == list(selected)
        assert sum(e["row"]["ticks"] for e in rows) <= 4685533

    if args.action == "check":
        print(len(selected), "repeated assignments,", len(runner.manifest["files"]), "inputs.")
    elif args.action == "seal":
        runner.seal()
    elif args.action == "run":
        runner.run(acquire, check, audit, workers=2)
    else:
        generation.check_private(runner, check, audit)
        print("Verified all repeated assignments.")


if __name__ == "__main__":
    main()
