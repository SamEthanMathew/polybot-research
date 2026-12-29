"""Additional-layout experiment. Stage 1 creates all Standard/Once pairs."""

import argparse
from collections import defaultdict
import os
from pathlib import Path

import acg_fixed_runs as x


TRACKS = ("desert-2", "desert-4", "desert-5", "summer-1", "summer-2", "summer-3", "summer-6",
          "winter-2", "winter-4")
ARMS = ("standard", "once")
HISTORY = ("acg-extension/transfer", "acg-extension/development", "acg-exchange/release",
           "acg-followup/crossref/pairs", "acg-followup/crossref/source",
           "acg-followup/independent/paired-feasibility", "acg-followup/independent/source-generation",
           "acg-followup/independent/recovery", "acg-followup/crossref/pilot")
HIST = [x.ROOT / f"results/research/{s}.json" for s in HISTORY]
BASE = "layouts"
PHASE = "layouts/generation"
PLAN = x.DOC / BASE / "protocol.md"
WORKER = x.ROOT / "tools/acg_layout_generate.mjs"
VERIFY = x.ROOT / "tools/acg_pruning_verify.mjs"
CAP = 20_000_000
N = 8
LABELS = tuple((track,r) for track in TRACKS for r in range(N))


def historical_labels():
    labels = set()
    def visit(obj):
        if isinstance(obj, list):
            for item in obj:
                visit(item)
        elif isinstance(obj, dict):
            for key, item in obj.items():
                if key == "stream" and isinstance(item, int):
                    labels.add(item & 0xffffffff)
                else:
                    visit(item)
    for path in HIST:
        visit(x.read(path))
    assert len(labels) == 1660
    return sorted(labels)


def spaced_streams():
    """Separate the observed Mulberry32 state intervals across study arms."""
    ring = 2**32
    inverse = pow(0x6D2B79F5, -1, ring)
    labels = historical_labels()
    positions = [s * inverse % ring for s in labels]
    streams = {key:{} for key in LABELS}
    for phase, base in (("generation",820000000), ("recovery",870000000)):
        for track, r in LABELS:
            start = base + TRACKS.index(track)*100000 + r*1000
            for s in range(start, start+1000):
                pos = s * inverse % ring
                if all(100000 <= (pos-prior) % ring <= ring-100000 for prior in positions):
                    streams[track, r][phase] = s
                    positions.append(pos)
                    break
            else:
                raise ValueError("no sufficiently separated stream in reserved range")
    return [dict(track=t, replicate=r, **streams[t,r]) for t,r in LABELS], labels


def prepare():
    if not __debug__:
        raise RuntimeError("Use standard Python with integrity assertions enabled")
    streams, history = spaced_streams()
    order = [(t, r, arm) for t,r in LABELS for arm in ARMS]
    files = [*x.baseline_files(TRACKS), *HIST, PLAN, WORKER, VERIFY, Path(__file__),
             x.ROOT / "tools/acg_crossref_pair_observer.mjs", x.ROOT / "tools/acg_independent_pair.mjs"]
    manifest = x.make_manifest(PHASE, order, files, max_workers=10, cap=CAP, streams=streams,
                               plan_sha256=x.sha(PLAN), prior_labels=history,
                               history_sha256={name:x.sha(path) for name,path in zip(HISTORY,HIST,strict=True)})
    return x.FixedStudy(PHASE, manifest), {(v["track"],v["replicate"]):v for v in streams}


def verify_recording(row):
    if row["finish_ms"] is None:
        return None
    return x.node(VERIFY, row, timeout=300)


def verified(row, verification, limit):
    finish = row["finish_ms"] is not None
    assert finish == (verification is not None) == ("recording" in row) == (row["terminal"] == "finish")
    assert finish == (row["input_sha256"] is not None) == (row["verified"] is True)
    if finish:
        assert verification["fresh_process_verified"] and 0 < row["finish_ms"] <= limit
        actual, reference = (verification[k+"_crossings"] for k in ("candidate","reference"))
        assert len(actual) == len(reference)
        assert verification["strict_violations"] == [
            dict(checkpoint=i, frame=a, limit=b+2000) for i,(a,b) in enumerate(zip(actual,reference)) if a > b+2000
        ]
        assert verification["verification_replay_ticks"] == row["base_ms"] + 2*row["finish_ms"]
        assert verification["verifier_calls"] == 1
    return dict(row={k:v for k,v in row.items() if k != "recording"}, verification=verification,
                acquisition_verifier_calls=int(finish), acquisition_verification_replay_ticks=row["finish_ms"] or 0)


def validate(job, data, streams):
    t, rep, arm = job
    row = data["row"]
    assert (row["track"],row["replicate"],row["arm"]) == job
    assert row["stream"] == streams[t,rep]["generation"] and row["cap"] == CAP
    assert row["terminal"] in {"finish", "no_candidate", "limit"}
    limit = row["base_ms"] + 300
    decisions = row["decisions"]
    assert row["base_ms"] <= row["ticks"] <= row["base_ms"] + 517000 * len(decisions) < CAP
    first, draws = None, 0
    for i,d in enumerate(decisions):
        assert d["s"] == 1000*i < limit and draws < d["draws"] < 100000
        draws = d["draws"]
        assert d["selected"] == d["winners"][int(arm == "once" and first is None)]
        if first is None and d["choices"][0] != d["choices"][1]:
            first = d["s"]
        assert d["selected"] >= 0 or i == len(decisions)-1
    assert row["draws"] == draws and row["first_split"] == first
    assert (row["terminal"] == "no_candidate") == (decisions[-1]["selected"] == -1)
    if row["terminal"] == "limit":
        assert decisions[-1]["s"] < limit <= decisions[-1]["s"] + 1000
    if row["finish_ms"] is not None:
        assert decisions[-1]["s"] < row["finish_ms"] <= decisions[-1]["s"] + 1000
    return verified(row, data["verification"], limit)


def audit(entries):
    pairs = defaultdict(dict)
    for e in entries:
        t, r, arm = e["job"]
        pairs[t,r][arm] = e["row"]
    assert len(entries) == len(LABELS)*2 and list(pairs) == list(LABELS)
    for pair in pairs.values():
        a, b = (pair[arm] for arm in ARMS)
        for key in ("source_sha256", "prefix_sha256", "first_split", "base_ms", "stream"):
            assert a[key] == b[key]
        split = a["first_split"]
        if split is None:
            assert a["decisions"] == b["decisions"] and a["input_sha256"] == b["input_sha256"]
        for d, e in zip(a["decisions"], b["decisions"]):
            assert d["draws"] == e["draws"]
            if split is None or d["s"] <= split:
                assert {k:v for k,v in d.items() if k != "selected"} == {k:v for k,v in e.items() if k != "selected"}


def check_private(study, validate_entry, final_audit):
    seal = study.check(full=True)
    public, status = x.read(study.target), x.read(study.ledger)
    assert public["manifest_sha256"] == status["manifest_sha256"] == seal
    assert public["completed"] and status["completed"] and x.sha(study.target) == status["result_sha256"]
    assert public["parameters"] == study.manifest["parameters"]
    for i, (job, entry, dispatch) in enumerate(zip(study.jobs, public["jobs"], status["jobs"], strict=True)):
        assert entry["job"] == list(job) == dispatch["job"]
        assert entry["status"] == dispatch["status"] == "completed"
        assert dispatch["private_sha256"] == x.sha(study.row_path(i))
        saved = x.read(study.row_path(i))
        assert saved["manifest_sha256"] == seal and saved["job"] == entry["job"]
        assert entry == dict(job=list(job), status="completed", wall_ms=dispatch["wall_ms"],
                             **validate_entry(job, saved["data"]))
    final_audit(public["jobs"])
    return public


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "seal", "run", "audit"])
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    os.chdir(x.ROOT)
    study, streams = prepare()

    def acquire(job):
        t,r,arm = job
        row = x.node(WORKER, dict(track=t, replicate=r, stream=streams[t,r]["generation"],
                                 arm=arm, cap=CAP), timeout=3600)
        return dict(row=row, verification=verify_recording(row))

    def check(job, data):
        return validate(job, data, streams)

    if args.action == "check":
        print(len(study.jobs), "first passes,", len(streams)*2, "spaced streams,", len(study.manifest["files"]), "inputs")
    elif args.action == "seal":
        study.seal()
    elif args.action == "run":
        study.run(acquire, check, audit, workers=args.workers)
    else:
        check_private(study, check, audit)
        print("All generation records and acquisition digests agree.")


if __name__ == "__main__":
    main()
