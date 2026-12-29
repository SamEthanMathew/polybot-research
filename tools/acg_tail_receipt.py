"""Publish a redacted acquisition receipt or check it from the numerical supplement."""
from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path

import acg_tail_display as display
import acg_tail_sensitivity as sensitivity
import acg_tail_validation as validation
import acg_tail_verify as checks

PHASES = dict(reconstruct=checks.PHASE_A,extend=checks.PHASE_B,validation=validation.OUTPUT)
RECEIPT = checks.OUT / "receipt.json"
MANIFEST_A = "29756418e6f102e24784e734fc2d0f780d131ed6b1eae4ea4063139905aedc46"


def exported(items):
    row = dict(items)
    assert len(row) == len(items)
    assert not {"recording","recordings","keys","tape","controls","trackData"} & row.keys()
    return row


def consistency(history, reconstructions, extensions):
    # Mulberry32 advances its unsigned 32-bit counter by a fixed odd increment.
    # Paired assignments deliberately share a stream. Check different pairs.
    ring = 1 << 32
    unit = pow(0x6D2B79F5,-1,ring)
    starts = sorted({r["stream"]*unit % ring for r in history.values()})
    assert len(starts) == 122
    spacing = min((b-a)%ring for a,b in zip(starts,starts[1:]+starts[:1]))
    assert spacing == 1_342_404
    draws = max([r["end_draws"] for r in reconstructions.values()]
                +[r["standard"]["path"][-1]["draws"] for r in extensions.values()])
    assert draws < spacing
    seen = {}
    for job,row in reconstructions.items():
        for branch in [row]+([extensions[job][p] for p in checks.ARMS] if job in extensions else []):
            end = branch["endpoint"]
            key = (job[0],end["input_sha256"])
            signature = (end,branch["check"]["crossings"])
            assert seen.setdefault(key,signature) == signature
    direct = 0
    for r in extensions.values():
        aligned = r["aligned"]["endpoint"]
        searched = r["standard"]["endpoint"]
        if aligned["finished"] and aligned["frame"] <= r["base_ms"]+1300:
            # The full aligned finish was scored and lies inside the first
            # commitment, so no subsequent realignment can displace it.
            assert searched["finished"] and searched["frame"] <= aligned["frame"]
            direct += 1
    print("Smallest pair-stream spacing",spacing,"draws. Largest observed counter",draws)
    print("Aligned finishes inside Standard's first commitment",direct)
    finished = [r["finish_ms"] for r in history.values() if r["finish_ms"] is not None]
    # acg_deadline.mjs checks each success, then verify_finished in
    # acg_deadline_runs.py repeats that check with a fresh engine per track.
    assert (len(finished),sum(finished)) == (591,21_546_367)
    print("Historical two-pass validation implied by code and times",
          2*sum(finished),"direct ticks and",2*len(finished),"game verifier requests.")


def check_progress(history, a, b, info):
    audit = display.checkpoint_audit(history,a,b)
    assert audit == info
    all_jobs,timely,other = (audit[x] for x in ("timeouts","all_timely","others"))
    assert all_jobs["n"] == 385 and all_jobs["missing"] == 262
    assert all_jobs["with_late_crossing"] == 44 and all_jobs["late_crossings"] == 80
    assert [audit[x]["n"] for x in ("missing_no_late_observed","missing_with_late_observed",
                                     "all_reached_but_late","all_timely")] == [244,18,26,97]
    assert timely["n"] == timely["same_winners"] == timely["prior_endings"]["limit"] == 97
    assert other["n"] == 288 and other["same_winners"] == 0
    assert other["prior_endings"] == dict(early=6,first_empty=140,later_empty=141,limit=1,finish=0)
    assert audit["prior_limit"]["n"] == 98
    assert timely["finishes"] == dict(aligned=78,standard=90)
    assert other["finishes"] == audit["additional_crossings"] == dict(aligned=0,standard=0)
    exception, = audit["prior_limits_outside_all_timely"]
    assert exception["job"] == ["winter-3",10,5,"standard",3000,"exchange"]
    assert exception["first_different_decision"] == [[24000,40,28113],[24000,53,28113]]
    assert exception["strict_violations"] == [dict(checkpoint=4,frame=28024,limit=27896)]
    assert not any(exception["finishes"].values())
    print("Of 385 original timeouts, 97 had every checkpoint on time and 288 did not.")
    print("The 98th prior limit was",exception["job"],"with a +128 ms breach at checkpoint 5.")


def phase_info(name, path):
    raw = validation.RAW / name
    manifest = checks.read(raw/"manifest.json")
    state = checks.read(raw/"dispatch.json")
    result = checks.read(path)
    digest = checks.sha(raw/"manifest.json")
    assert digest == state["manifest_sha256"] == result["manifest_sha256"]
    assert state["completed"] and state["result_sha256"] == checks.sha(path)
    assert manifest["parameters"] == result["parameters"]
    assert manifest["schedule"] == [r["job"] for r in state["jobs"]] == [r["job"] for r in result["jobs"]]
    assert not list(raw.glob("error-*.json"))
    for i,entry in enumerate(state["jobs"]):
        assert entry["status"] == "completed" and entry["wall_ms"] == result["jobs"][i]["wall_ms"]
        assert checks.sha(raw/f"job-{i:04d}.json") == entry["private_sha256"]
    exposed = {}
    for source,h in manifest["files"].items():
        file = Path(source)
        assert checks.sha(file) == h
        if file.parent == validation.DOC or file.name.startswith("acg_tail_") or file.name=="acg_fixed_runs.py":
            exposed[str(file.relative_to(checks.ROOT))] = h
    return dict(manifest_sha256=digest,dispatch_sha256=checks.sha(raw/"dispatch.json"),
                started=state["started"],ended=state["ended"],jobs=len(manifest["schedule"]),
                first_dispatch=min(r["started"] for r in state["jobs"]),
                summed_elapsed_ms=sum(r["wall_ms"] for r in state["jobs"]),
                named_input_count=len(manifest["files"]),acquisition_sources=exposed,
                schedule_sha256=checks.compact_hash(manifest["schedule"]),result_sha256=checks.sha(path),
                node=manifest["node"],python=manifest["python"].split()[0],git=manifest["git"])


def verify(receipt):
    for path in checks.OUT.rglob("*.json"):
        json.loads(path.read_bytes(),object_pairs_hook=exported)
    history,strata,a,b = checks.read_verified()
    consistency(history,a,b)
    summary = checks.summarize(history,strata,a,b)
    assert summary == checks.read(checks.OUT/"summary.json")
    assert sensitivity.compute() == checks.read(sensitivity.SUMMARY)
    extra = validation.verify()
    assert extra["accepted"] == summary["work"]["extension"]["distinct_late_successes"]
    figure = checks.read(checks.OUT/"display.json")
    assert figure["checks"] == extra
    for path,expected in figure["inputs"].items():
        assert checks.sha(checks.ROOT/path) == expected
    for path,expected in figure["outputs"].items():
        assert checks.sha(checks.OUT/path) == expected
    progress = display.checkpoint_rows(history,strata,a,b)
    bounds = display.checkpoint_bounds(summary,progress)
    assert bounds == figure["post_hoc_checkpoint_bounds"]
    assert bounds == dict(minimum_numerator_without_new_crossings=67,necessary_missing_checkpoint_8s_borrowed=54)
    check_progress(history,a,b,figure["post_hoc_checkpoint_audit"])
    for name,rows in (("cells",display.table(summary)),("finish-events",display.events(summary,history,b)),
                      ("paired-recovery",display.paired(summary,history,b)),("acg_tail_checkpoints",progress)):
        assert display.encode(rows) == (checks.OUT/f"{name}.csv").read_bytes()
    assert set(receipt) == set(PHASES)
    previous = None
    for name,path in PHASES.items():
        info = receipt[name]
        phase = checks.read(path)
        assert info["manifest_sha256"] == phase["manifest_sha256"]
        assert info["result_sha256"] == checks.sha(path)
        assert info["schedule_sha256"] == checks.compact_hash([r["job"] for r in phase["jobs"]])
        assert info["jobs"] == len(phase["jobs"])
        assert info["summed_elapsed_ms"] == sum(r["wall_ms"] for r in phase["jobs"])
        assert info["named_input_count"] >= info["jobs"]
        assert info["node"] == "v24.11.1"
        checks.digest(info["dispatch_sha256"])
        start,first,end = [datetime.fromisoformat(info[k]) for k in ("started","first_dispatch","ended")]
        assert start <= first <= end and (previous is None or previous <= start)
        previous = end
        for file,h in info["acquisition_sources"].items():
            assert file.startswith(("docs/research/acg-followup/extension-tail/","tools/acg_tail_","tools/acg_fixed_runs.py"))
            if (checks.ROOT / file).exists():
                assert checks.sha(checks.ROOT/file) == h
    assert receipt["reconstruct"]["manifest_sha256"] == MANIFEST_A
    for path in (validation.INTENT,sensitivity.INTENT):
        intent = checks.read(path)
        assert receipt["reconstruct"]["started"] <= intent["created"] < receipt["extend"]["first_dispatch"]
        assert 0 <= intent["prior_reconstructions"] < 976
    print("Verified all numerical summaries, CSV tables, display digests, and redacted acquisition receipt.")
    print("Private hashes and physics require the original offline workspace for independent checks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",nargs="?",default="verify",choices=("publish","verify"))
    if parser.parse_args().action == "publish":
        import acg_fixed_runs as fixed
        assert not RECEIPT.exists()
        data = {name:phase_info(name,path) for name,path in PHASES.items()}
        verify(data)
        fixed.write(RECEIPT,data,private=False)
    else:
        verify(checks.read(RECEIPT))
