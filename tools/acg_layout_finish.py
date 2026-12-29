"""Offline completion comparison on the additional layouts. Only after the original ledger is closed."""

import argparse
import hashlib
import os
from pathlib import Path

import acg_finish_checks as audit
import acg_fixed_runs as fixed
import acg_layout_generate as gen

TOOLS = fixed.ROOT / "tools"
WORKER = TOOLS / "acg_layout_finish.mjs"
REPLAY = TOOLS / "acg_tail_replay.mjs"


def prepare():
    subjects = audit.schedule()
    parent = fixed.RAW / "layouts/recovery"
    manifest = parent / "manifest.json"
    dispatch = parent / "dispatch.json"
    old = fixed.read(dispatch)
    public = fixed.read(audit.PARENT)
    assert old["manifest_sha256"] == public["manifest_sha256"] == fixed.sha(manifest)
    assert old["completed"] and old["result_sha256"] == fixed.sha(audit.PARENT)
    files = fixed.baseline_files(sorted({k[0] for k in subjects if k != audit.EMPTY}))
    files += [
        Path(__file__),
        Path(gen.__file__),
        audit.PLAN,
        audit.INTENT,
        audit.PLAN.parent / "finish-measurement.md",
        audit.PARENT,
        manifest,
        dispatch,
        WORKER,
        REPLAY,
        TOOLS / "acg_finish_record.mjs",
        TOOLS / "acg_tail_core.mjs",
        TOOLS / "acg_finish_checks.py",
        TOOLS / "acg_tail_verify.py",
        TOOLS / "acg_factorial_audit.py",
        TOOLS / "acg_report_io.py",
    ]
    inputs = {}
    for i, (a, b) in enumerate(zip(old["jobs"], public["jobs"], strict=True)):
        assert a["job"] == b["job"] and a["status"] == b["status"] == "completed"
        job = tuple(a["job"])
        if job not in subjects:
            continue
        path = parent / f"job-{i:04d}.json"
        assert fixed.sha(path) == a["private_sha256"]
        item = fixed.read(path)
        assert item["job"] == a["job"] and item["manifest_sha256"] == old["manifest_sha256"]
        assert item["data"]["row"] == subjects[job] == b["row"]
        recording = item["data"]["cutoff_recording"]
        assert hashlib.sha256(recording.encode()).hexdigest() == b["row"]["cutoff"]["recording_sha256"]
        files.append(path)
        inputs[job] = dict(prior=b["row"], recording=recording)
    assert set(inputs) == set(subjects) - {audit.EMPTY}
    spec = fixed.make_manifest(
        audit.PHASE,
        list(subjects),
        files,
        max_workers=4,
        plan_sha256=fixed.sha(audit.PLAN),
        intent_sha256=fixed.sha(audit.INTENT),
        parent_sha256=fixed.sha(audit.PARENT),
        timeouts=len(inputs),
    )
    return fixed.FixedStudy(audit.PHASE, spec), inputs, subjects


def execute(task):
    data = fixed.node(WORKER, task, timeout=900)
    name = task["prior"]["track"]
    for key in audit.BRANCHES:
        rec = data[key]
        if rec is None:
            continue
        trial = {**rec["endpoint"], "recording": rec["recording"]}
        rec["verification"] = fixed.node(REPLAY, dict(name=name, expected=trial, cutoff=data["saved"]), timeout=300)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "run", "audit"))
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    os.chdir(fixed.ROOT)
    study, inputs, subjects = prepare()

    def acquire(job):
        return {"empty": True} if job == audit.EMPTY else execute(inputs[job])

    def validate(job, data):
        return audit.reduced(job, subjects[job], data)

    def check(entries):
        assert [tuple(e["job"]) for e in entries] == list(subjects)
        for job, e in zip(subjects, entries, strict=True):
            audit.check(job, subjects[job], e["row"])

    if args.action == "seal":
        study.seal()
    elif args.action == "run":
        study.run(acquire, validate, check, workers=args.workers)
    else:
        gen.check_private(study, validate, check)
        print(len(audit.verify()), "verified extension starting histories")


if __name__ == "__main__":
    main()
