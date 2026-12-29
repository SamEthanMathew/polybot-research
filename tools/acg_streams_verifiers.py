"""Offline GJS and Chrome checks on every successful additional stream encoding.

Use only after fast/streams closes. Before verification, check inventories the
closed source files. Afterwards check audits the public numerical ledger.
Only run submits recordings to the isolated local verifier processes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import threading
from pathlib import Path

if __package__:
    from . import acg_fast_verifiers as local
    from . import acg_streams_verifiers_audit as audit
else:
    import acg_fast_verifiers as local
    import acg_streams_verifiers_audit as audit

ROOT = audit.ROOT
RAW = local.RAW / "streams"
base, require = audit.base, audit.require


def inventory():
    """Match every private row to its public reduction before deduplicating tapes."""
    play, streams, parent_sha256 = audit.sources()
    labels = audit.successful(play, streams)
    manifest, dispatch = RAW / "manifest.json", RAW / "dispatch.json"
    status = json.loads(dispatch.read_bytes())
    require(status["completed"] is True and status["result_sha256"] == parent_sha256, "unfinished streams parent")
    raw = manifest.read_bytes()
    seal = hashlib.sha256(raw).hexdigest()
    require(seal == streams["manifest_sha256"] == status["manifest_sha256"], "changed source manifest")
    source = json.loads(raw)
    require(source["study"] == streams["study"] and source["parameters"] == streams["parameters"], "source settings")
    require(source["schedule"] == [e["job"] for e in streams["jobs"]], "changed source schedule")
    files = [audit.PLAN, audit.OUT / "play/results.json", audit.OUT / "streams/results.json", manifest, dispatch]
    by_label, tapes = {}, {}
    for i, (entry, original) in enumerate(zip(streams["jobs"], status["jobs"], strict=True)):
        path = RAW / f"job-{i:04d}.json"
        raw = path.read_bytes()
        require(
            original["status"] == "completed" and original["private_sha256"] == hashlib.sha256(raw).hexdigest(),
            "source digest",
        )
        saved = json.loads(raw)
        require(saved["manifest_sha256"] == seal, "source seal")
        require(saved["job"] == entry["job"] == original["job"], "source label")
        require(original["wall_ms"] == entry["wall_ms"], "source duration")
        require(saved["data"].keys() == {"row", "verification"}, "private row fields")
        local.recover_tapes("streams", i, entry, saved["data"], labels, by_label, tapes)
        files.append(path)
    batches = base.batches(labels, by_label)
    return batches, tapes, files, audit.parameters(parent_sha256, labels, batches)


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
        exe, runtime = local.runtime_files(chrome, tracks)
        files.extend(runtime)
    files.extend(
        [
            Path(__file__),
            Path(audit.__file__),
            Path(local.__file__),
            Path(base.__file__),
            ROOT / "tests/test_acg_streams_verifiers.py",
            ROOT / "tools/acg_layout_generate.py",
            ROOT / "docs/research/acg-followup/browser/protocol.md",
            ROOT / "docs/research/acg-followup/stock-replay/protocol.md",
            local.HARNESS,
            local.BROWSER,
            local.MESSAGES,
            *fixed.baseline_files(tracks),
        ]
    )
    manifest = fixed.make_manifest(audit.PHASE, list(jobs), files, **params)
    study = fixed.FixedStudy(audit.PHASE, manifest)
    isolated = threading.local()

    def acquire(job):
        if not jobs[job]:
            return base.empty()
        # Both subprocesses inherit the restriction from this dispatch thread.
        if not getattr(isolated, "ready", False):
            chrome.secure_network()
            isolated.ready = True
        return local.run_batch(job[0], local.requests(jobs[job], tapes), exe, chrome.CACHE)

    def validate(job, data):
        return base.checked(jobs[job], data)

    def finish(entries):
        require([tuple(e["job"]) for e in entries] == list(jobs), "changed verifier schedule")

    return study, acquire, validate, finish


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "seal", "run", "audit"))
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    os.chdir(ROOT)
    if args.action == "check":
        if not audit.TARGET.exists():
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
            if not audit.TARGET.exists():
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
