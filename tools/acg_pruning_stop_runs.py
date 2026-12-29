"""Replay four fixed short-horizon cases and record each final candidate stop."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import acg_pruning_runs as pilot

ROOT = pilot.ROOT
PLAN = ROOT / "docs/research/acg-followup/pruning-stop/protocol.md"
SCRIPT = ROOT / "tools/acg_pruning_stop_run.mjs"
SOURCE = pilot.OUT / "pilot.json"
SOURCE_AUDIT = pilot.OUT / "audit.json"
RAW = ROOT / "runs/research/acg-followup/pruning-stop"
OUT = ROOT / "results/research/acg-followup/pruning-stop/results.json"
EXPECTED = (
    ("desert-1", 7, 0, "once", 8000, "exchange", "short"),
    ("summer-7", 8, 1, "standard", 8000, "exchange", "short"),
    ("winter-3", 7, 0, "once", 8000, "exchange", "short"),
    ("winter-5", 7, 2, "standard", 8000, "exchange", "short"),
)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare():
    jobs, pairs, arms, old_manifest, _ = pilot.prepare()
    old_seal = pilot.assert_seal(old_manifest)
    source = pilot.read(SOURCE)
    if not source["completed"] or source["manifest_sha256"] != old_seal:
        raise ValueError("original pruning pilot is incomplete or has a different seal")
    short = [job for job in jobs if job[-1] == "short"]
    if tuple(short) != EXPECTED:
        raise ValueError("the observed pilot does not contain the fixed diagnostic schedule")
    previous = {tuple(e["job"]): e["row"] for e in source["jobs"] if e["status"] == "completed"}
    if any(job not in previous for job in short):
        raise ValueError("missing original short-policy row")
    audit = pilot.read(SOURCE_AUDIT)
    if not audit["all_matched"] or audit["pilot_sha256"] != sha(SOURCE):
        raise ValueError("original fresh-process audit does not match the pilot")
    paths = [PLAN, SCRIPT, Path(__file__).resolve(), SOURCE, SOURCE_AUDIT, pilot.RAW / "manifest.json"]
    manifest = {
        "study": "post-hoc four-case short-horizon stop diagnostic",
        "schedule": [list(job) for job in short],
        "original_manifest_sha256": old_seal,
        "python": sys.version,
        "node": old_manifest["node"],
        "files": {str(path.resolve()): sha(path.resolve()) for path in paths},
    }
    return short, pairs, arms, old_manifest, previous, manifest


def assert_seal(manifest, old_manifest):
    path = RAW / "manifest.json"
    if not path.is_file() or pilot.read(path) != manifest:
        raise ValueError("diagnostic manifest differs")
    if pilot.assert_seal(old_manifest) != manifest["original_manifest_sha256"]:
        raise ValueError("original pilot seal differs")
    for name, expected in manifest["files"].items():
        if sha(Path(name)) != expected:
            raise ValueError("diagnostic source changed after sealing")
    return sha(path)


def validate(row, job, pairs, arms, previous):
    final = row.pop("final_pool")
    pilot.validate(row, job, pairs, arms)
    old = previous[job]

    def keep(value):
        return {k: v for k, v in value.items() if k not in ("cpu_us", "wall_ms", "recording")}

    if keep(row) != keep(old):
        raise ValueError("replayed short-policy non-timing fields differ")
    if row["terminal"] != "no_candidate" or not row["path"] or row["path"][-1]["finite"] != 0:
        raise ValueError("fixed diagnostic case did not end in an empty pool")
    path = row["path"][-1]
    cases = final["candidates"]
    if final["start_frame"] != path["a"] or len(cases) != 129 or [c["index"] for c in cases] != list(range(129)):
        raise ValueError("incomplete final candidate pool")
    if any(
        c["finite"] or c["reason"] not in ("checkpoint_timeout", "horizon_timeout", "horizon", "finish") for c in cases
    ):
        raise ValueError("unexpected final candidate classification")
    if sum(c["stop_frame"] - final["start_frame"] for c in cases) != path["steps"]:
        raise ValueError("candidate step counts do not sum to the final decision")
    for case in cases:
        if case["reason"] in ("checkpoint_timeout", "horizon_timeout"):
            if case["deadline"] is None or case["stop_frame"] <= case["deadline"]:
                raise ValueError("timeout candidate has no expired pending checkpoint")
    return final


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seal", action="store_true")
    cli.add_argument("--run", action="store_true")
    args = cli.parse_args()
    if args.seal == args.run:
        raise ValueError("choose exactly one of --seal or --run")
    os.chdir(ROOT)
    jobs, pairs, arms, old_manifest, previous, manifest = prepare()
    if args.seal:
        if RAW.exists() or OUT.exists():
            raise ValueError("diagnostic already started")
        RAW.mkdir(parents=True, mode=0o700)
        RAW.chmod(0o700)
        pilot.write(RAW / "manifest.json", manifest)
        print("Sealed the four fixed post-hoc jobs:", sha(RAW / "manifest.json"))
        return
    seal = assert_seal(manifest, old_manifest)
    if OUT.exists():
        raise ValueError("existing output requires inspection; do not overwrite")
    output = {
        "completed": False,
        "manifest_sha256": seal,
        "original_pilot_sha256": sha(SOURCE),
        "jobs": [{"job": list(job), "status": "pending"} for job in jobs],
    }
    pilot.write(OUT, output)
    for job, entry in zip(jobs, output["jobs"], strict=True):
        assert_seal(manifest, old_manifest)
        entry["status"] = "running"
        pilot.write(OUT, output)
        try:
            payload = pilot.release.payload(job[:6], arms)
            payload["policy"] = job[6]
            proc = subprocess.run(
                ["nice", "-n", "8", str(pilot.NODE), str(SCRIPT)],
                cwd=ROOT,
                input=json.dumps(payload),
                capture_output=True,
                text=True,
                check=True,
                timeout=2400,
            )
            row = json.loads(proc.stdout)
            final = validate(row, job, pairs, arms, previous)
            entry.update(status="completed", matched_original_non_timing=True, final_pool=final)
            pilot.write(OUT, output)
            print(
                job[0], job[3], "matched original short path; recorded", len(final["candidates"]), "stops", flush=True
            )
        except Exception as exc:
            entry.update(status="technical_error", error_type=type(exc).__name__)
            pilot.write(OUT, output)
            print(job[0], "technical error; dispatch stopped", file=sys.stderr, flush=True)
            raise
    assert_seal(manifest, old_manifest)
    output["completed"] = True
    pilot.write(OUT, output)
    print("Completed all four fixed post-hoc diagnostics.")


if __name__ == "__main__":
    main()
