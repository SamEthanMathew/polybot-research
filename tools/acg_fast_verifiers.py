"""One fixed offline verification phase across all faster-reference successes.

Run after the generation, qualification and play ledgers close. `check` audits
a completed verification ledger or inventories closed source inputs before
sealing. Only `run` submits recordings to the two restricted local workers.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from importlib.metadata import version
from pathlib import Path

if __package__:
    from . import acg_fast_verifiers_audit as audit
else:
    import acg_fast_verifiers_audit as audit

ROOT = audit.ROOT
RAW = ROOT / "runs/research/acg-followup/fast"
HARNESS = ROOT / "tools/polysim/acg_verify_gjs.js"
BROWSER = ROOT / "tools/acg_browser_worker.py"
MESSAGES = ROOT / "tools/acg_browser_message.js"
META = ROOT / "results/research/acg-audit/replay.json"
HARNESS_SHA = "4db089400d245b1c914363c4d05a984e33143e1dfee2d8b37578cfc3e3115672"
BROWSER_SHA = "b4892a05308bdbd491a921dfa6242bf61beb72d2f3b38fa0c578693dfd5a434b"
MESSAGES_SHA = "2180ba6e02ac24f0cde19b574223b84b591544ee0b6c8d7b07c42d18621d3520"
META_SHA = "645657538114a8753e6d34af70b2fd36f6a55bbfd2b8d885e961cb27a98905b7"
require = audit.require


def private_entries(phase, entry, data):
    if phase == "qualification":
        expected = entry["qualification"]
        require(
            {k: v for k, v in data.items() if k != "full"} == {k: v for k, v in expected.items() if k != "full"},
            "changed private qualification",
        )
        return data["full"]
    return [data]


def recover_tapes(phase, index, entry, data, labels, by_label, tapes):
    """Match every source row, including failures, before taking its exact encoding."""
    slots = audit.slots(phase, index, entry)
    for (name, public), private in zip(slots, private_entries(phase, entry, data), strict=True):
        local = private["row"]
        require({k: v for k, v in local.items() if k != "recording"} == public["row"], "changed private assignment")
        require(private["verification"] == public["verification"], "changed private fresh replay")
        if name not in labels:
            require(local["finish_ms"] is None and "recording" not in local, "unmatched recording")
            continue
        track, frame, digest = labels[name]
        require(
            (local["track"], local["finish_ms"], local["input_sha256"]) == (track, frame, digest), "source identity"
        )
        require(name not in by_label, "repeated source occurrence")
        tape = local.get("recording")
        require(isinstance(tape, str) and tape, "missing private successful encoding")
        signature = hashlib.sha256(tape.encode("utf-8")).hexdigest()
        require(tapes.setdefault(signature, tape) == tape, "encoding digest collision")
        by_label[name] = signature


def inventory():
    history, hashes = audit.sources()
    labels = audit.successful(history)
    by_label, tapes = {}, {}
    files = [audit.PLAN]
    for phase, ledger in history.items():
        parent = RAW / phase
        manifest, dispatch = parent / "manifest.json", parent / "dispatch.json"
        status = json.loads(dispatch.read_bytes())
        source = json.loads(manifest.read_bytes())
        require(status["completed"] is True and status["result_sha256"] == hashes[phase], "unfinished parent")
        require(audit.sha(manifest) == ledger["manifest_sha256"] == status["manifest_sha256"], "changed input manifest")
        require(
            source["study"] == ledger["study"] and source["parameters"] == ledger["parameters"], "source parameters"
        )
        require(source["schedule"] == [e["job"] for e in ledger["jobs"]], "changed source schedule")
        files.extend((audit.OUT / phase / "results.json", manifest, dispatch))
        for idx, (entry, original) in enumerate(zip(ledger["jobs"], status["jobs"], strict=True)):
            f = parent / f"job-{idx:04d}.json"
            require(original["status"] == "completed" and original["private_sha256"] == audit.sha(f), "source digest")
            saved = json.loads(f.read_bytes())
            require(
                entry["job"] == saved["job"] == original["job"] and original["wall_ms"] == entry["wall_ms"],
                "private source label or duration",
            )
            require(saved["manifest_sha256"] == ledger["manifest_sha256"], "source seal")
            recover_tapes(phase, idx, entry, saved["data"], labels, by_label, tapes)
            files.append(f)
    batches = audit.batches(labels, by_label)
    params = audit.parameters(hashes, labels, batches)
    return batches, tapes, files, params


def requests(items, tapes):
    payload = []
    for item in items:
        identity = item["encoding_sha256"]
        tape = tapes[identity]
        require(hashlib.sha256(tape.encode("utf-8")).hexdigest() == identity, "private encoding changed")
        for offset in audit.OFFSETS:
            target = item["frame"] + offset
            require(type(target) is int and target > 0, "invalid target")
            payload.append(dict(recording=tape, target=target))
    return payload


def runtime_files(chrome, tracks):
    from playwright._impl._driver import compute_driver_executable

    require(version("playwright") == audit.PLAYWRIGHT and chrome.VERSION == audit.CHROME, "unexpected browser runtime")
    require(sha_paths_ok(), "changed offline verifier harness or replay metadata")
    exe = Path(shutil.which("gjs")).resolve()
    require(subprocess.check_output([exe, "--version"], text=True).strip() == "gjs 1.80.2", "wrong GJS")
    libs = re.findall(r"=> (/\S+)", subprocess.check_output(["ldd", exe], text=True))
    runtime = [Path(p).resolve() for p in libs if "libgjs." in p or "libmozjs" in p]
    require(len(runtime) == 2, "wrong GJS runtime libraries")
    meta = json.loads(META.read_bytes())
    require(meta["game"] == "0.6.3" and chrome.CACHE == ROOT / ".cache/polytrack/0.6.3", "different offline engine")
    for name, signature in meta["engine"].items():
        require(audit.sha(chrome.CACHE / name) == signature, "changed offline engine asset")
    for t in tracks:
        require(audit.sha(chrome.CACHE / "tracks" / (t + ".json")) == meta["tracks"][t]["sha256"], "track digest")
    deps = [
        exe,
        *runtime,
        *map(Path, compute_driver_executable()),
        chrome.CHROME,
        Path("/usr/lib/x86_64-linux-gnu/libseccomp.so.2"),
    ]
    return exe, deps


def sha_paths_ok():
    return all(
        audit.sha(p) == s
        for p, s in ((META, META_SHA), (HARNESS, HARNESS_SHA), (BROWSER, BROWSER_SHA), (MESSAGES, MESSAGES_SHA))
    )


def run_batch(track, payload, exe, cache):
    """No command line contains a recording. Only complete Boolean arrays are public."""
    require(track in audit.TRACKS and 0 < len(payload) <= 3 * audit.BATCH, "invalid local batch")
    args = dict(cwd=ROOT, text=True, capture_output=True, check=True, input=json.dumps(payload), timeout=audit.TIMEOUT)
    t0 = time.monotonic()
    proc = subprocess.run(["nice", "-n", "8", exe, HARNESS, cache, track], **args)
    require(not proc.stderr, "unexpected GJS diagnostic")
    parsed = json.loads(proc.stdout)
    require(set(parsed) == {"gjs", "values"}, "unexpected GJS fields")
    g = dict(version=parsed["gjs"], answers=parsed["values"], elapsed_ms=round(1000 * (time.monotonic() - t0)))
    shell = subprocess.run(["nice", "-n", "12", sys.executable, "-B", BROWSER, track], **args)
    return dict(gjs=g, browser=json.loads(shell.stdout))


def prepare():
    if not __debug__:
        raise RuntimeError("Use Python without -O")
    if __package__:
        from . import acg_browser_worker as chrome
        from . import acg_fixed_runs as fixed
    else:
        import acg_browser_worker as chrome
        import acg_fixed_runs as fixed

    jobs, tapes, files, params = inventory()
    tracks = sorted({track for (track, _), items in jobs.items() if items})
    exe = None
    if tracks:
        exe, runtime = runtime_files(chrome, tracks)
        files.extend(runtime)
    files.extend(
        [
            Path(__file__),
            Path(audit.__file__),
            ROOT / "tests/test_acg_fast_verifiers.py",
            ROOT / "tools/acg_layout_generate.py",
            ROOT / "docs/research/acg-followup/browser/protocol.md",
            ROOT / "docs/research/acg-followup/stock-replay/protocol.md",
            HARNESS,
            BROWSER,
            MESSAGES,
            *fixed.baseline_files(tracks),
        ]
    )
    manifest = fixed.make_manifest(audit.PHASE, list(jobs), files, **params)
    study = fixed.FixedStudy(audit.PHASE, manifest)
    isolated = threading.local()

    def acquire(job):
        if not jobs[job]:
            return audit.empty()
        # Apply socket restrictions to this thread before spawning *either*
        # child. The existing Chrome wrapper also constrains its entire tree.
        if not getattr(isolated, "ready", False):
            chrome.secure_network()
            isolated.ready = True
        return run_batch(job[0], requests(jobs[job], tapes), exe, chrome.CACHE)

    def check(job, data):
        return audit.checked(jobs[job], data)

    def finish(entries):
        require([tuple(e["job"]) for e in entries] == list(jobs), "changed verification schedule")

    return study, acquire, check, finish


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "seal", "run", "audit"))
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    os.chdir(ROOT)
    target = audit.OUT / "verify/results.json"
    if args.action == "check":
        if not target.exists():
            batches, _, _, params = inventory()
            print(json.dumps(dict(batches=len(batches), **params), sort_keys=True))
            return
    else:
        study, acquire, validate, finish = prepare()
        if args.action == "seal":
            study.seal()
            return
        if args.action == "run":
            study.run(acquire, validate, finish, workers=args.workers)
            if not target.exists():
                return
        else:
            from acg_layout_generate import check_private

            check_private(study, validate, finish)
    result = audit.verify()
    print(json.dumps(result, sort_keys=True))
    if result["mismatches"]:
        raise SystemExit("Unexpected typed replies preserved for review")


if __name__ == "__main__":
    main()
