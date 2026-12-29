"""Separate, fixed checks of five complete historical sweeps and late finish recordings."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time

import acg_tail_verify as checks

ROOT = checks.ROOT
DOC = ROOT / "docs/research/acg-followup/extension-tail"
RAW = ROOT / "runs/research/acg-followup/extension-tail"
RUN = ROOT / "tools/acg_tail_rerun.mjs"
GJS_HARNESS = ROOT / "tools/polysim/acg_verify_gjs.js"
CACHE = ROOT / ".cache/polytrack/0.6.3"
INTENT = checks.OUT / "validation-intent.json"
OUTPUT = checks.OUT / "validation/results.json"


def jobs(history):
    picked = [min(j for j,r in history.items()
                  if j[0] == track and j[4:] == (8000,"exchange") and r["terminal"] == "limit")
              for track in checks.TRACKS]
    assert [j[1:4] for j in picked] == [(7,i,"once") for i in (0,1,0,0,2)]
    assert sum(history[j]["ticks"] for j in picked) == 55_899_870
    return [("rerun",*j) for j in picked] + [("stock",t) for t in checks.TRACKS]


def runtime_files():
    exe = Path(shutil.which("gjs"))
    assert subprocess.check_output([exe,"--version"],text=True).strip() == "gjs 1.80.2"
    info = subprocess.check_output(["ldd",exe],text=True)
    libs = [Path(p).resolve() for p in re.findall(r"=> (/\S+)",info)
            if "libgjs." in p or "libmozjs" in p]
    assert len(libs) == 2
    return [exe,*libs]


def specifications(history):
    files = [DOC / "validation-protocol.md",Path(__file__).resolve(),Path(checks.__file__),
             RUN,GJS_HARNESS,ROOT / "tools/polysim/acg_deadline.mjs"]
    return dict(schedule=[list(j) for j in jobs(history)],history_sha256=checks.sha(checks.HISTORY),
                reconstruction_manifest_sha256=checks.sha(RAW / "reconstruct/manifest.json"),
                runtime={p.name:checks.sha(p) for p in runtime_files()},
                hashes={str(p.relative_to(ROOT)):checks.sha(p) for p in files})


def freeze():
    import acg_fixed_runs as fixed
    assert not INTENT.exists() and not (RAW / "extend/manifest.json").exists()
    history,_ = checks.history()
    a = checks.read(RAW / "reconstruct/dispatch.json")
    assert not a["completed"]
    content = dict(created=fixed.now(),
                   prior_reconstructions=sum(j["status"] == "completed" for j in a["jobs"]),
                   specification=specifications(history))
    fixed.write(INTENT,content,private=False)
    print("Fixed five full reruns and five stock-worker groups before extensions.",checks.sha(INTENT))


def identities(track, rows):
    return sorted({(r[p]["endpoint"]["frame"],r[p]["endpoint"]["input_sha256"])
                   for j,r in rows.items() if j[0] == track
                   for p in checks.ARMS if r[p]["endpoint"]["finished"]})


def validate(job,r,hist,a,b):
    if job[0] == "rerun":
        key = job[1:]
        assert tuple(r["label"]) == key
        for field in ("base_ms","stream","prefix_sha256","lock_sha256","draws","path","ticks"):
            assert r[field] == hist[key][field]
        assert r["endpoint"] == a[key]["endpoint"]
        assert not r["endpoint"]["finished"] and r["endpoint"]["frame"] == r["base_ms"]+300
        assert r["cpu_us"] > 0 and r["worker_ms"] > 0
    else:
        assert job[0] == "stock" and r["track"] == job[1] and r["gjs"] == 18002
        items = identities(job[1],b)
        assert [(x["frame"],x["input_sha256"]) for x in r["verdicts"]] == items
        assert all(x["answers"] == [True,False,False] for x in r["verdicts"])
        assert r["requests"] == 3 * len(items) and r["worker_ms"] >= 0
    return r


def audit(entries,hist,a,b):
    rows = checks.phase_rows(entries,jobs(hist))
    for job,row in rows.items():
        validate(job,row,hist,a,b)
    reruns = [r for j,r in rows.items() if j[0] == "rerun"]
    stock = [r for j,r in rows.items() if j[0] == "stock"]
    assert len(reruns) == len(stock) == 5
    return dict(full_sweeps=len(reruns),steps=sum(r["ticks"] for r in reruns),
                sweep_cpu_us=sum(r["cpu_us"] for r in reruns),
                sweep_elapsed_ms=sum(r["wall_ms"] for r in reruns),
                stock_elapsed_ms=sum(r["wall_ms"] for r in stock),
                accepted=sum(len(r["verdicts"]) for r in stock),
                rejected_off_by_one=2*sum(len(r["verdicts"]) for r in stock))


def gjs(track,rows,raw):
    start = time.monotonic()
    distinct = identities(track,rows)
    encodings = {}
    for key,row in rows.items():
        if key[0] != track:
            continue
        source = checks.read(raw[key])
        assert tuple(source["job"]) == key
        for p in checks.ARMS:
            endpoint = source["data"][p]["endpoint"]
            assert {k:v for k,v in endpoint.items() if k != "recording"} == row[p]["endpoint"]
            if endpoint["finished"]:
                index = (endpoint["frame"],endpoint["input_sha256"])
                assert encodings.setdefault(index,endpoint["recording"]) == endpoint["recording"]
    assert sorted(encodings) == distinct
    verdicts = []
    for i in range(0,len(distinct),8):
        chunk = distinct[i:i+8]
        batch = [dict(recording=encodings[key],target=key[0]+offset) for key in chunk for offset in (0,-1,1)]
        proc = subprocess.run(["nice","-n","8","gjs",GJS_HARNESS,CACHE,track],
                              cwd=ROOT,input=json.dumps(batch),text=True,capture_output=True,
                              check=True,timeout=90+10*len(batch))
        result = json.loads(proc.stdout)
        assert not proc.stderr and result["gjs"] == 18002
        values = result["values"]
        assert len(values) == len(batch) and all(type(x) is bool for x in values)
        verdicts.extend(dict(frame=t,input_sha256=h,answers=values[3*j:3*j+3])
                        for j,(t,h) in enumerate(chunk))
    return dict(track=track,gjs=18002,requests=len(distinct)*3,verdicts=verdicts,
                worker_ms=round(1000*(time.monotonic()-start)))


def collect():
    import acg_fixed_runs as fixed
    import acg_tail_runs as stages
    if hasattr(os,"sched_setaffinity"):
        os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[-2:])
    hist,strata,a,b = checks.read_verified()
    assert checks.summarize(hist,strata,a,b) == checks.read(checks.OUT / "summary.json")
    assert checks.read(INTENT)["specification"] == specifications(hist)
    _, arms, files, _ = stages.prepare()
    files.extend([INTENT,Path(__file__),DOC / "validation-protocol.md",RUN,GJS_HARNESS,
                  checks.PHASE_A,checks.PHASE_B,checks.OUT / "summary.json",*runtime_files()])
    for folder,target in (("reconstruct",checks.PHASE_A),("extend",checks.PHASE_B)):
        scope = RAW / folder
        state = checks.read(scope/"dispatch.json")
        assert state["completed"] and state["result_sha256"] == checks.sha(target)
        assert state["manifest_sha256"] == checks.sha(scope/"manifest.json")
        files.extend([scope/"dispatch.json",scope/"manifest.json"])
        for i,entry in enumerate(state["jobs"]):
            path = scope / f"job-{i:04d}.json"
            assert entry["status"] == "completed" and checks.sha(path) == entry["private_sha256"]
            files.append(path)
    raw = {j:RAW/"extend"/f"job-{i:04d}.json" for i,j in enumerate(b)}
    manifest = fixed.make_manifest("Additional verification of fixed-trajectory extensions",
                                   jobs(hist),files,max_workers=2,intent_sha256=checks.sha(INTENT),
                                   phase_a_sha256=checks.sha(checks.PHASE_A),phase_b_sha256=checks.sha(checks.PHASE_B))
    study = fixed.FixedStudy("extension-tail/validation",manifest)
    if not study.raw.exists():
        study.seal()

    def acquire(job):
        if job[0] == "rerun":
            return fixed.node(RUN,stages.deadline.release.payload(job[1:],arms))
        return gjs(job[1],b,raw)

    def check(job,row):
        return validate(job,row,hist,a,b)

    def complete(entries):
        return audit(entries,hist,a,b)

    if not OUTPUT.exists():
        study.run(acquire,check,complete,workers=2)
    if OUTPUT.exists():
        print(stages.finish_check(study,check,complete))


def verify():
    hist,_,a,b = checks.read_verified()
    data = checks.read(OUTPUT)
    assert data["completed"]
    checks.digest(data["manifest_sha256"])
    p = data["parameters"]
    assert p["intent_sha256"] == checks.sha(INTENT)
    assert p["phase_a_sha256"] == checks.sha(checks.PHASE_A)
    assert p["phase_b_sha256"] == checks.sha(checks.PHASE_B)
    intent = checks.read(INTENT)["specification"]
    assert intent["schedule"] == [list(j) for j in jobs(hist)]
    assert intent["history_sha256"] == checks.ORIGINAL_SHA
    assert intent["reconstruction_manifest_sha256"] == checks.read(checks.PHASE_A)["manifest_sha256"]
    for name,digest in intent["hashes"].items():
        if (ROOT / name).is_file():
            assert checks.sha(ROOT / name) == digest
    return audit(data["jobs"],hist,a,b)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",nargs="?",choices=("freeze","collect","verify"),default="verify")
    action = parser.parse_args().action
    if action == "freeze":
        freeze()
    elif action == "collect":
        collect()
    else:
        print(verify())
