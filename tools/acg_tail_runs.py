"""Two locally sealed phases for the fixed-trajectory allowance diagnostic."""
from __future__ import annotations

import argparse
import os
from pathlib import Path

import acg_deadline_runs as deadline
import acg_fixed_runs as fixed
import acg_tail_verify as checks

ROOT = fixed.ROOT
S = deadline.s
FOLDER = "extension-tail"
DOC = fixed.DOC / FOLDER / "protocol.md"
RAW = fixed.RAW / FOLDER
SCRIPT = ROOT / "tools/acg_tail_run.mjs"
REPLAY = ROOT / "tools/acg_tail_replay.mjs"
HISTORICAL_MANIFEST = S.RAW / "deadline-manifest.json"


def prepare():
    hist, strata = checks.history()
    old = fixed.read(checks.HISTORY)
    assert fixed.sha(HISTORICAL_MANIFEST) == old["manifest_sha256"]
    original = fixed.read(HISTORICAL_MANIFEST)["conditions"]
    assert original["node_sha256"] == fixed.sha(fixed.NODE)
    assert original["git"] == "81522d328dadf1003bddf2a1678400949f2de0d9"
    assert [tuple(j) for j in original["schedule"]] == list(hist)
    for k,v in original["sha256"].items():
        assert fixed.sha(ROOT/k) == v
    for k,v in old["hashes"].items():
        assert original["sha256"][k] == v
    pairs,arms = deadline.release.source()
    assert deadline.schedule(pairs,arms) == list(hist)
    comparisons = deadline.comparisons()
    files = [
        DOC, Path(__file__), Path(checks.__file__), Path(deadline.__file__),
        Path(deadline.release.__file__), Path(S.__file__),
        SCRIPT, REPLAY, ROOT / "tools/acg_tail_core.mjs", ROOT / "tools/acg_tail_test.mjs",
        checks.HISTORY, checks.RELEASE, HISTORICAL_MANIFEST,
        *(ROOT/k for k in original["sha256"]),
        *fixed.baseline_files(checks.TRACKS),
    ]
    for key in pairs:
        files.append(S.path_for("dev",*key))
    for job,row in hist.items():
        deadline.verify(row,job,pairs,arms,comparisons)
        path = S.path_for("deadline",*job)
        raw = fixed.read(path)
        assert raw["manifest_sha256"] == old["manifest_sha256"]
        assert {k:v for k,v in raw["row"].items() if k != "recording"} == row
        assert ("recording" in raw["row"]) == (row["finish_ms"] is not None)
        files.append(path)
    extra = [job for job,row in hist.items() if row["terminal"] == "limit"]
    assert len(extra) == 385 and len(strata) == 244
    return hist,arms,files,extra


def study(phase, jobs, files, tails, **provenance):
    manifest = fixed.make_manifest(
        "Adaptive fixed-trajectory final-allowance diagnostic", jobs, files,
        phase=phase, max_workers=2, historical_allowance_ms=300, extended_allowance_ms=2000,
        max_aligned_steps=1700, max_standard_steps=311300, policies=list(checks.ARMS),
        history_sha256=checks.ORIGINAL_SHA, release_sha256=checks.RELEASE_SHA,
        extension_schedule=[list(j) for j in tails], **provenance)
    return fixed.FixedStudy(f"{FOLDER}/{phase}",manifest)


def replay(name, endpoint, cutoff=None):
    return fixed.node(REPLAY,dict(name=name,expected=endpoint,cutoff=cutoff))


def private_endpoint(row):
    assert isinstance(row["recording"],str) and row["recording"]
    return {k:v for k,v in row.items() if k != "recording"}


def finish_check(study, validate, audit):
    seal = study.check(full=True)
    status = fixed.read(study.ledger)
    assert status["completed"] and status["manifest_sha256"] == seal
    assert status["result_sha256"] == fixed.sha(study.target)
    output = fixed.read(study.target)
    assert output["completed"] and output["manifest_sha256"] == seal
    assert output["parameters"] == study.manifest["parameters"]
    assert [e["job"] for e in status["jobs"]] == study.manifest["schedule"]
    for i,(entry,published) in enumerate(zip(status["jobs"],output["jobs"],strict=True)):
        assert entry["status"] == "completed" and entry["private_sha256"] == fixed.sha(study.row_path(i))
        private = fixed.read(study.row_path(i))
        assert private["manifest_sha256"] == seal and private["job"] == entry["job"]
        reduced = validate(study.jobs[i],private["data"])
        assert published == dict(job=entry["job"],status="completed",wall_ms=entry["wall_ms"],**reduced)
    return audit(output["jobs"])


def run(action,workers):
    os.chdir(ROOT)
    hist, arms, files, tails = prepare()
    first = study("reconstruct",list(hist),files,tails)
    if action == "inspect":
        print("Validated all historical inputs and schedules.",len(first.jobs),"rows,",len(tails),"timeouts.")
        print(len(first.manifest["files"]),"files in Phase A. No simulations started.")
        return
    if action == "seal":
        RAW.mkdir(mode=0o700,parents=True,exist_ok=False)
        first.seal()
        return

    def acquire_a(job):
        archived = fixed.read(S.path_for("deadline",*job))["row"].get("recording")
        pair = deadline.release.payload(job,arms)["pair"]
        payload = dict(phase="reconstruct",job=job,pair=pair,prior=hist[job],archived=archived)
        row = fixed.node(SCRIPT,payload)
        row["check"] = replay(job[0],row["endpoint"])
        return row

    def validate_a(job,data):
        assert tuple(data["job"]) == job
        row = {k:v for k,v in data.items() if k != "job"}
        row["endpoint"] = private_endpoint(row["endpoint"])
        checks.check_a(job,row,hist[job])
        return row

    def audit_a(rows):
        return checks.validate_a(rows,hist)

    if action == "run" and not first.target.exists():
        first.run(acquire_a,validate_a,audit_a,workers)
        if not first.target.exists():
            return
    a = finish_check(first,validate_a,audit_a)
    print(fixed.now(),"Reconstruction complete. All 591 successful archival tapes match.",flush=True)
    prior = {j:first.row_path(i) for i,j in enumerate(first.jobs)}
    second = study("extend",tails,[*files,first.plan,first.ledger,first.target,*prior.values()],tails,
                   prior_manifest_sha256=fixed.sha(first.plan),prior_result_sha256=fixed.sha(first.target))

    def acquire_b(job):
        cut = fixed.read(prior[job])["data"]
        payload = dict(phase="extend",job=job,cut=cut)
        row = fixed.node(SCRIPT,payload)
        for p in checks.ARMS:
            row[p]["check"] = replay(job[0],row[p]["endpoint"],row["cutoff"])
        return row

    def validate_b(job,data):
        assert tuple(data["job"]) == job
        row = {k:v for k,v in data.items() if k != "job"}
        for p in checks.ARMS:
            row[p] = dict(row[p],endpoint=private_endpoint(row[p]["endpoint"]))
        checks.check_b(job,row,hist[job],a[job])
        return row

    def audit_b(rows):
        return checks.validate_b(rows,hist,a)

    if action == "run" and not second.target.exists():
        if not second.raw.exists():
            second.seal()
        second.run(acquire_b,validate_b,audit_b,workers)
        if not second.target.exists():
            return
    finish_check(second,validate_b,audit_b)
    summary = checks.summarize(*checks.read_verified())
    destination = checks.OUT / "summary.json"
    if action == "run" and not destination.exists():
        fixed.write(destination,summary,private=False)
    assert summary == fixed.read(destination)
    print(fixed.now(),"Checked all 976 histories and 385 pairs of extensions.",flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("inspect","seal","run","audit"))
    parser.add_argument("--workers",type=int,choices=(1,2),default=2)
    args = parser.parse_args()
    if args.action == "run" and hasattr(os,"sched_setaffinity"):
        allowed = sorted(os.sched_getaffinity(0))
        os.sched_setaffinity(0,allowed[-args.workers:])
    run(args.action,args.workers)
