"""Seal or run the fixed, offline continuation-pruning feasibility pilot."""

import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import acg_release_runs as release

S = release.study
ROOT = S.ROOT
DOC = ROOT / "docs/research/acg-followup/pruning/protocol.md"
STOP = ROOT / "results/research/acg-exchange/stop_cases.csv"
OUT = ROOT / "results/research/acg-followup/pruning"
RAW = ROOT / "runs/research/acg-followup/pruning"
NODE = Path.home() / ".local/node/bin/node"
SCRIPT = ROOT / "tools/acg_pruning_run.mjs"
VERIFY = ROOT / "tools/acg_pruning_verify.mjs"
SCHEDULE = (("desert-1", "once"), ("summer-7", "standard"), ("winter-3", "once"), ("winter-5", "standard"))
POLICIES = ("original", "short")


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_text())


def write(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    q = p.with_suffix(p.suffix + ".part")
    q.write_text(json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n")
    q.replace(p)


def prepare():
    pairs, arms = release.source()
    with STOP.open(newline="") as f:
        rows = list(csv.DictReader(f))
    eligible = [
        r for r in rows if r["early"] == "0" and r["n"] == "129" and r["late"] == "129" and r["within_action"] == "0"
    ]
    assert len(rows) == 146 and len(eligible) == 100
    assert sum(r["early"] == "1" for r in rows) == 6
    assert sum(r["early"] == "0" and r["within_action"] != "0" for r in rows) == 40
    jobs = []
    for track, receiver in SCHEDULE:
        candidate = min(
            (int(r["seed"]), int(r["worker"])) for r in eligible if r["track"] == track and r["receiver"] == receiver
        )
        seed, worker = candidate
        assert (track, seed, worker) in pairs
        for policy in POLICIES:
            jobs.append((track, seed, worker, receiver, 8000, "exchange", policy))
    assert jobs == [
        ("desert-1", 7, 0, "once", 8000, "exchange", "original"),
        ("desert-1", 7, 0, "once", 8000, "exchange", "short"),
        ("summer-7", 8, 1, "standard", 8000, "exchange", "original"),
        ("summer-7", 8, 1, "standard", 8000, "exchange", "short"),
        ("winter-3", 7, 0, "once", 8000, "exchange", "original"),
        ("winter-3", 7, 0, "once", 8000, "exchange", "short"),
        ("winter-5", 7, 2, "standard", 8000, "exchange", "original"),
        ("winter-5", 7, 2, "standard", 8000, "exchange", "short"),
    ]
    meta = read(S.AUDIT / "replay.json")
    game = ROOT / ".cache/polytrack" / meta["game"]
    files = [
        DOC,
        STOP,
        SCRIPT,
        VERIFY,
        ROOT / "tools/acg_pruning_contract.mjs",
        ROOT / "tools/acg_pruning_contract_test.mjs",
        Path(__file__).resolve(),
        Path(release.__file__).resolve(),
        Path(S.__file__).resolve(),
        release.PLAN,
        release.DEV,
        S.AUDIT / "replay.json",
        NODE,
        Path(sys.executable).resolve(),
        *sorted(release.HISTORY.glob("swap-*.json")),
        *sorted((ROOT / "tools/polysim").glob("*.mjs")),
        *sorted(p for p in game.iterdir() if p.is_file()),
    ]
    for track, seed, worker, receiver, _, _, _ in jobs[::2]:
        files.extend(
            (
                S.path_for("dev", track, seed, worker),
                S.path_for("release", track, seed, worker, receiver, 8000, "exchange"),
                ROOT / "runs/tas" / f"{track}.json",
                game / "tracks" / f"{track}.json",
            )
        )
    files = sorted(set(p.resolve() for p in files), key=str)
    manifest = {
        "schedule": [list(j) for j in jobs],
        "step_cap": 8000000,
        "node": subprocess.check_output([str(NODE), "--version"], text=True).strip(),
        "python": sys.version,
        "git": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "files": {str(p): sha(p) for p in files},
    }
    assert manifest["node"] == "v24.11.1"
    flow = {
        "rows": len(rows),
        "early_before_release": 6,
        "first_action_failures": 40,
        "continuation_pruned": 100,
        "selected_cases": 4,
        "unselected_continuation_pruned": 96,
        "eligible_by_track_receiver": dict(sorted(Counter(f"{r['track']}/{r['receiver']}" for r in eligible).items())),
        "selection": "fixed receiver types per track, then lexicographically first eligible seed and worker",
        "schedule": [list(j) for j in jobs],
    }
    return jobs, pairs, arms, manifest, flow


def assert_seal(manifest):
    p = RAW / "manifest.json"
    assert p.is_file() and read(p) == manifest, "missing or changed manifest"
    for name, value in manifest["files"].items():
        assert sha(Path(name)) == value, f"changed sealed input: {name}"
    return sha(p)


def validate(row, job, pairs, arms):
    track, seed, worker, receiver, h, mode, policy = job
    assert [row[k] for k in ("track", "seed", "worker", "receiver", "h", "mode", "policy")] == list(job)
    assert (
        row["b"] == pairs[track, seed, worker]["b"] and row["base_ms"] == arms[track, seed, worker, receiver]["base_ms"]
    )
    assert row["prefix_sha256"] == pairs[track, seed, worker]["prefix"][release.RECEIVERS.index(receiver)]
    assert row["cap"] == 8000000 and row["ticks"] <= row["cap"]
    assert row["ticks"] == row["base_ms"] + row["prefix_ticks"] + sum(p["steps"] for p in row["path"])
    assert row["terminal"] in ("finish", "limit", "no_candidate", "budget")
    assert (
        (row["terminal"] == "finish")
        == (row["finish_ms"] is not None)
        == (row["verified"] is True)
        == ("recording" in row)
    )
    assert all(0 <= p["finite"] <= 129 and 0 <= p["expired_at_horizon"] <= 129 for p in row["path"])
    assert all(p["a"] == row["b"] + h + 1000 * i for i, p in enumerate(row["path"]))
    if row["finish_ms"] is not None:
        assert row["finish_ms"] <= row["base_ms"] + 300
    old = read(S.path_for("release", track, seed, worker, receiver, h, mode))["row"]
    assert row["prefix_sha256"] == old["prefix_sha256"] and row["lock_sha256"] == old["lock_sha256"]
    if policy == "original":
        for key in ("stream", "terminal", "end_frame", "prefix_ticks", "draws", "ticks", "finish_ms", "input_sha256"):
            assert row[key] == old[key], f"original differs: {key}"
        assert [{k: p[k] for k in ("a", "steps", "draws", "index")} for p in row["path"]] == old["path"]
        assert row["terminal"] == "no_candidate" and row["path"][0]["finite"] == 0


def run(jobs, pairs, arms, manifest):
    seal = assert_seal(manifest)
    output = {
        "protocol": "continuation-pruning-pilot",
        "manifest_sha256": seal,
        "completed": False,
        "jobs": [{"job": list(job), "status": "pending"} for job in jobs],
    }
    public = OUT / "pilot.json"
    if public.exists():
        output = read(public)
        assert output["manifest_sha256"] == seal and [r["job"] for r in output["jobs"]] == [list(j) for j in jobs]
    else:
        write(public, output)
    for job, entry in zip(jobs, output["jobs"], strict=True):
        if entry["status"] == "completed":
            continue
        assert entry["status"] == "pending", "prior interruption or error requires inspection"
        assert_seal(manifest)
        entry["status"] = "running"
        write(public, output)
        start = time.monotonic()
        name = "-".join(map(str, job))
        try:
            payload = release.payload(job[:6], arms)
            payload["policy"] = job[6]
            proc = subprocess.run(
                ["nice", "-n", "8", str(NODE), str(SCRIPT)],
                cwd=ROOT,
                input=json.dumps(payload),
                capture_output=True,
                text=True,
                check=True,
                timeout=2400,
            )
            row = json.loads(proc.stdout)
            validate(row, job, pairs, arms)
            write(RAW / (name + ".json"), {"row": row, "manifest_sha256": seal})
            verification = None
            if row["finish_ms"] is not None:
                proc = subprocess.run(
                    ["nice", "-n", "8", str(NODE), str(VERIFY)],
                    cwd=ROOT,
                    input=json.dumps(row),
                    capture_output=True,
                    text=True,
                    check=True,
                    timeout=300,
                )
                verification = json.loads(proc.stdout)
                assert verification["fresh_process_verified"] and verification["strict_violations"] == []
            reduced = {k: v for k, v in row.items() if k != "recording"}
            entry.update(
                status="completed",
                row=reduced,
                verification=verification,
                acquisition_verification_replay_ticks=row["finish_ms"] or 0,
                acquisition_verifier_calls=int(row["finish_ms"] is not None),
                total_wall_ms=round(1000 * (time.monotonic() - start)),
            )
            write(public, output)
            print(track_label(job), row["terminal"], "ticks", row["ticks"], flush=True)
        except Exception as exc:
            entry.update(status="technical_error", error_type=type(exc).__name__)
            write(public, output)
            write(RAW / (name + "-error.json"), {"error": repr(exc)})
            print(track_label(job), "technical error; dispatch stopped", flush=True)
            raise
    assert_seal(manifest)
    output["completed"] = True
    write(public, output)
    print("Completed all eight fixed jobs.", flush=True)


def track_label(job):
    return f"{job[0]} {job[1]} {job[2]} {job[3]} {job[6]}"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seal", action="store_true")
    p.add_argument("--run", action="store_true")
    args = p.parse_args()
    assert args.seal != args.run
    os.chdir(ROOT)
    jobs, pairs, arms, manifest, flow = prepare()
    if args.seal:
        assert not RAW.exists() and not (OUT / "pilot.json").exists(), "pilot already started"
        RAW.mkdir(parents=True, mode=0o700)
        RAW.chmod(0o700)
        write(RAW / "manifest.json", manifest)
        flow["manifest_sha256"] = sha(RAW / "manifest.json")
        write(OUT / "eligibility.json", flow)
        print("Sealed", len(jobs), "fixed jobs; manifest", flow["manifest_sha256"])
    else:
        run(jobs, pairs, arms, manifest)


if __name__ == "__main__":
    main()
