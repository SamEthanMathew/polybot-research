"""Separately rerun the 98 prior final-limit cases, or check the reduced rerun ledger."""
from __future__ import annotations

import argparse
import base64
from collections import Counter
import hashlib
import json
import os
from pathlib import Path

import acg_tail_validation as validation
import acg_tail_verify as checks

DOC = validation.DOC / "acg_tail_limits_protocol.md"
RUN = checks.ROOT / "tools/acg_tail_limits.mjs"
INTENT = checks.OUT / "acg_tail_limits_intent.json"
RESULT = checks.OUT / "acg_tail_limits/results.json"
RECEIPT = checks.OUT / "acg_tail_limits_receipt.json"
PRIOR_RECEIPT = checks.OUT / "receipt.json"
RAW = validation.RAW / "acg_tail_limits"
EXCEPTION = ("winter-3",10,5,"standard",3000,"exchange")
EXPECTED_STEPS = 1_089_226_744


def inputs():
    hist,_,a,b = checks.read_verified()
    old = {checks.label(r):r for r in checks.read(checks.RELEASE)["rows"] if checks.label(r) in b}
    assert set(old) == set(b)
    jobs = [j for j in b if old[j]["terminal"]=="limit"]
    assert len(jobs) == len(set(jobs)) == 98
    assert Counter(j[4:] for j in jobs) == dict(zip(checks.CELLS,(19,42,11,26)))
    assert Counter(j[0] for j in jobs) == dict(zip(checks.TRACKS,(22,7,33,13,23)))
    assert sum(hist[j]["ticks"] for j in jobs)==EXPECTED_STEPS
    assert sum(len(hist[j]["path"]) for j in jobs)==2298
    assert not set(jobs) & {j[1:] for j in validation.jobs(hist) if j[0]=="rerun"}
    timely = set()
    for j in b:
        actual,ref = (a[j]["check"][k] for k in ("crossings","reference_crossings"))
        if len(actual)==len(ref) and all(t<=r+2000 for t,r in zip(actual,ref)):
            timely.add(j)
    assert len(timely)==97 and set(jobs)==timely|{EXCEPTION}
    for arm,n in zip(checks.ARMS,(78,90)):
        successes = {j for j,r in b.items() if r[arm]["endpoint"]["finished"]}
        assert len(successes)==n and successes<=timely
    return jobs,hist,a,b


def public_sources():
    return [DOC,RUN,Path(__file__).resolve(),Path(checks.__file__),Path(validation.__file__),
            checks.HISTORY,checks.RELEASE,checks.PHASE_A,checks.PHASE_B,checks.OUT/"summary.json",
            validation.INTENT]


def specification(jobs):
    return dict(schedule=[list(j) for j in jobs],steps=EXPECTED_STEPS,decisions=2298,
                files={str(p.relative_to(checks.ROOT)):checks.sha(p) for p in public_sources()})


def freeze():
    import acg_fixed_runs as fixed
    jobs,*_ = inputs()
    assert not RAW.exists() and not INTENT.exists()
    assert not RESULT.exists() and not RECEIPT.exists()
    fixed.write(INTENT,dict(created=fixed.now(),post_hoc=True,specification=specification(jobs)),private=False)
    print("Fixed separate 98-case full search reruns.",checks.sha(INTENT))


def validate(job,row,hist,a):
    source = hist[job]
    assert source["terminal"]=="limit" and tuple(row["label"])==job
    for field in ("base_ms","b","prefix_ticks","stream","prefix_sha256","lock_sha256","draws","path","ticks"):
        assert row[field]==source[field]
    assert row["ticks"]==row["base_ms"]+row["prefix_ticks"]+sum(d["steps"] for d in row["path"])
    assert row["endpoint"]==a[job]["endpoint"]
    end = row["endpoint"]
    assert not end["finished"] and end["frame"]==row["base_ms"]+300
    assert row["compared_bytes"]==end["frame"]==row["decoded"]["frames"]
    assert row["byte_differences"]==0 and row["decoded"]["input_sha256"]==end["input_sha256"]
    assert row["cpu_us"]>0 and row["worker_ms"]>0
    assert row["decoded"]["cpu_us"]>0 and row["decoded"]["worker_ms"]>0
    assert "private_bytes" not in row and "private_bytes" not in row["decoded"]
    return row


def reduce_private(job,raw,hist,a):
    search,decoded = raw["search"],raw["decoded"]
    candidate = base64.b64decode(search["private_bytes"],validate=True)
    reconstructed = base64.b64decode(decoded["private_bytes"],validate=True)
    assert hashlib.sha256(candidate).hexdigest()==search["endpoint"]["input_sha256"]
    assert hashlib.sha256(reconstructed).hexdigest()==decoded["input_sha256"]
    assert len(candidate)==len(reconstructed) and max(candidate)<=15
    differences = sum(x!=y for x,y in zip(candidate,reconstructed,strict=True))
    assert candidate==reconstructed
    public = {k:v for k,v in search.items() if k!="private_bytes"}
    public["decoded"] = {k:v for k,v in decoded.items() if k!="private_bytes"}
    public.update(compared_bytes=len(candidate),byte_differences=differences)
    return validate(job,public,hist,a)


def audit(entries,jobs,hist,a,b):
    rows = checks.phase_rows(entries,jobs)
    for job,r in rows.items():
        validate(job,r,hist,a)
    def totals(selected):
        return dict(cases=len(selected),steps=sum(rows[j]["ticks"] for j in selected),
                    decisions=sum(len(rows[j]["path"]) for j in selected),
                    compared_bytes=sum(rows[j]["compared_bytes"] for j in selected),
                    byte_differences=sum(rows[j]["byte_differences"] for j in selected),
                    search_cpu_us=sum(rows[j]["cpu_us"] for j in selected),
                    decoding_cpu_us=sum(rows[j]["decoded"]["cpu_us"] for j in selected),
                    summed_elapsed_ms=sum(rows[j]["wall_ms"] for j in selected),
                    covered_late_finishes={p:sum(b[j][p]["endpoint"]["finished"] for j in selected)
                                           for p in checks.ARMS})
    counts = totals(jobs)
    assert counts["steps"]==EXPECTED_STEPS and counts["decisions"]==2298
    assert counts["compared_bytes"]==2_826_008 and counts["byte_differences"]==0
    success = {j for j in jobs if any(b[j][p]["endpoint"]["finished"] for p in checks.ARMS)}
    assert len(success)==90 and counts["covered_late_finishes"]==dict(aligned=78,standard=90)
    assert all(j in success for j in b if any(b[j][p]["endpoint"]["finished"] for p in checks.ARMS))
    distinct = {(j[0],b[j][p]["endpoint"]["frame"],b[j][p]["endpoint"]["input_sha256"])
                for j in success for p in checks.ARMS if b[j][p]["endpoint"]["finished"]}
    assert len(distinct)==108
    return dict(overall=counts,by_track={t:totals([j for j in jobs if j[0]==t]) for t in checks.TRACKS},
                all_timely=totals([j for j in jobs if j!=EXCEPTION]),exception_job=list(EXCEPTION),
                rescued_cases=len(success),distinct_late_successes=len(distinct))


def parameters():
    return dict(max_workers=2,intent_sha256=checks.sha(INTENT),original_receipt_sha256=checks.sha(PRIOR_RECEIPT),
                earlier_validation_sha256=checks.sha(validation.OUTPUT),post_hoc=True,
                search_timeout_seconds=5400,decoder_timeout_seconds=300)


def collect(audit_only=False):
    import acg_fixed_runs as fixed
    import acg_tail_runs as stages
    import acg_tail_receipt as receipt
    if hasattr(os,"sched_setaffinity"):
        os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[-2:])
    jobs,hist,a,b = inputs()
    assert checks.read(INTENT)["specification"]==specification(jobs)
    previous = checks.read(PRIOR_RECEIPT)
    receipt.verify(previous)
    _,arms,files,_ = stages.prepare()
    files.extend([*public_sources(),INTENT,PRIOR_RECEIPT,validation.OUTPUT,Path(receipt.__file__),
                  Path(receipt.sensitivity.__file__),Path(receipt.display.__file__),checks.OUT/"display.json",
                  receipt.sensitivity.INTENT,receipt.sensitivity.SUMMARY,receipt.sensitivity.PLAN,receipt.display.PLAN,
                  validation.DOC/"validation-protocol.md",validation.RUN,validation.GJS_HARNESS])
    for name,path in receipt.PHASES.items():
        scope = validation.RAW/name
        assert receipt.phase_info(name,path)==previous[name]
        files.extend([scope/"dispatch.json",scope/"manifest.json"])
        files.extend(scope/f"job-{i:04d}.json" for i in range(previous[name]["jobs"]))
    manifest = fixed.make_manifest("Post-hoc audit of 98 prior final-limit cases",jobs,files,**parameters())
    study = fixed.FixedStudy("extension-tail/acg_tail_limits",manifest)
    if not study.raw.exists():
        assert not audit_only
        study.seal()
    raw_a = {j:validation.RAW/"reconstruct"/f"job-{i:04d}.json" for i,j in enumerate(a)}

    def acquire(job):
        # The controller subprocess has exited before the archived tape is decoded.
        search = fixed.node(RUN,stages.deadline.release.payload(job,arms),timeout=5400)
        original = checks.read(raw_a[job])
        assert tuple(original["job"])==job
        tape = original["data"]["endpoint"]
        decoded = fixed.node(RUN,dict(name=job[0],frames=tape["frame"],recording=tape["recording"]),timeout=300)
        return dict(search=search,decoded=decoded)

    def check(job,r):
        return reduce_private(job,r,hist,a)

    def complete(entries):
        return audit(entries,jobs,hist,a,b)

    if not RESULT.exists():
        assert not audit_only
        study.run(acquire,check,complete,workers=2)
        if not RESULT.exists():
            return
    summary = stages.finish_check(study,check,complete)
    ledger = checks.read(study.ledger)
    public = dict(started=ledger["started"],ended=ledger["ended"],named_inputs=len(manifest["files"]),
                  manifest_sha256=checks.sha(study.plan),dispatch_sha256=checks.sha(study.ledger),
                  result_sha256=checks.sha(RESULT),intent_sha256=checks.sha(INTENT),summary=summary)
    if not audit_only and not RECEIPT.exists():
        fixed.write(RECEIPT,public,private=False)
    assert checks.read(RECEIPT)==public
    print(verify())


def verify():
    jobs,hist,a,b = inputs()
    intent = checks.read(INTENT)
    assert intent["post_hoc"] is True and intent["specification"]==specification(jobs)
    def public(pairs):
        obj = dict(pairs)
        assert len(obj)==len(pairs) and not {"private_bytes","controls","recording","tape","keys"} & obj.keys()
        return obj
    result = json.loads(RESULT.read_bytes(),object_pairs_hook=public)
    receipt = checks.read(RECEIPT)
    assert result["study"]=="Post-hoc audit of 98 prior final-limit cases"
    assert result["completed"] is True and result["parameters"]==parameters()
    assert receipt["manifest_sha256"]==result["manifest_sha256"] and receipt["result_sha256"]==checks.sha(RESULT)
    checks.digest(receipt["manifest_sha256"])
    checks.digest(receipt["dispatch_sha256"])
    assert receipt["intent_sha256"]==checks.sha(INTENT) and receipt["named_inputs"]>2500
    assert checks.read(PRIOR_RECEIPT)["validation"]["ended"]<=receipt["started"]<=receipt["ended"]
    assert intent["created"]<=receipt["started"]
    summary = audit(result["jobs"],jobs,hist,a,b)
    assert receipt["summary"]==summary
    return summary["overall"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",nargs="?",default="verify",choices=("freeze","collect","audit","verify"))
    action = parser.parse_args().action
    if action=="freeze":
        freeze()
    elif action in ("collect","audit"):
        collect(audit_only=action=="audit")
    else:
        print(verify())
