"""Run the prespecified five-track penalty intervention. Private manifests and recordings stay in runs/."""

import argparse
import concurrent.futures as futures
import hashlib
import json
import shutil
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run without -O to retain validation checks")

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "runs/research/acg-extension"
OUT = ROOT / "results/research/acg-extension"
PLAN = ROOT / "docs/paper/acg2027/extension/protocol.md"
AUDIT = ROOT / "results/research/acg-audit"
JS = ROOT / "tools/polysim/acg_penalty.mjs"
DEV = ["desert-1", "summer-5", "summer-7", "winter-3", "winter-5"]
TRANSFER = [
    "desert-2",
    "desert-3",
    "desert-4",
    "desert-5",
    "summer-1",
    "summer-2",
    "summer-3",
    "summer-6",
    "winter-1",
    "winter-2",
    "winter-4",
]
OUTCOME = ("base_ms", "finish_ms", "first_changed", "n_changed", "ticks", "verified")
NODE = shutil.which("node")


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


def write(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(".part")
    tmp.write_text(json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
    tmp.replace(path)


def node(script, *args, payload=None):
    cmd = ["nice", "-n", "8", NODE, str(script), *map(str, args)]
    inp = None if payload is None else json.dumps(payload)
    return json.loads(subprocess.check_output(cmd, cwd=ROOT, text=True, input=inp))


def manifest(phase, tracks, jobs, extra=()):
    inputs = [PLAN, JS, Path(__file__).resolve(), AUDIT / "replay.json", AUDIT / "first_replay.json", *extra]
    inputs += sorted(p for p in JS.parent.glob("*.mjs") if not p.name.startswith("acg_"))
    inputs += [ROOT / f"runs/tas/{track}.json" for track in tracks]
    files = {str(p.relative_to(ROOT)): digest(p) for p in inputs}
    assert digest(PLAN) == "554a62fef53f483684c53ec2e7cd47e2b59416669014dabb19b3ba5c41760fa9"
    assert digest(AUDIT / "replay.json") == "645657538114a8753e6d34af70b2fd36f6a55bbfd2b8d885e961cb27a98905b7"
    assert digest(AUDIT / "first_replay.json") == "c0467a57c00bbde5d0b5a5941e48c9b3660b081165afbbda31cf68b3ada0c69b"
    fingerprint = {
        "phase": phase,
        "schedule": [list(job) for job in jobs],
        "sha256": files,
        "node": subprocess.check_output([NODE, "--version"], text=True).strip(),
        "node_sha256": digest(Path(NODE)),
        "python": sys.version,
        "git": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
    }
    assert fingerprint["node"] == read(AUDIT / "replay.json")["node"]
    path = RAW / f"{phase}-manifest.json"
    if path.exists():
        assert read(path)["conditions"] == fingerprint, "conditions changed, inspect provenance before resuming"
    else:
        write(path, {"start_utc": now(), "conditions": fingerprint})
    return digest(path)


def launch(tasks, count, run):
    start = time.monotonic()
    print(now(), len(tasks), "pending jobs with concurrency", count)
    pending = iter(tasks)
    completed = 0
    with futures.ThreadPoolExecutor(max_workers=count) as executor:
        active = {}
        while True:
            while len(active) < count and (job := next(pending, None)) is not None:
                active[executor.submit(run, *job)] = job
            if not active:
                return
            done, _ = futures.wait(active, return_when=futures.FIRST_COMPLETED)
            for result in done:
                task = active.pop(result)
                if result.exception() is not None:
                    print(now(), "failed validation, no further dispatch", task, repr(result.exception()), flush=True)
                ticks = result.result()
                completed += 1
                print(now(), completed, "/", len(tasks), *task, ticks, "steps", round(time.monotonic() - start), "s")


def verify_finished(rows, count):
    """Verify all selected transcripts again, with a fresh engine per track."""
    by_track = defaultdict(list)
    for r in rows:
        if r["finish_ms"] is not None:
            by_track[r["track"]].append({k: r[k] for k in ("finish_ms", "input_sha256", "recording")})

    def verify(track):
        group = by_track[track]
        hashes = node(JS, "verify", track, payload=group)
        assert hashes == [r["input_sha256"] for r in group]
        return sum(r["finish_ms"] for r in group)

    launch([(track,) for track in by_track], count, verify)
    return sum(map(len, by_track.values()))


def signature(row):
    return tuple(row[k] for k in OUTCOME)


def controls():
    return {(r["track"], r["seed"], r["worker"], r["scheme"]): r for r in read(AUDIT / "first_replay.json")["rows"]}


def gain(row):
    return max(0, row["base_ms"] - (row["finish_ms"] or row["base_ms"]))


def dev_jobs():
    meta = read(AUDIT / "replay.json")["tracks"]
    jobs = [(track, seed, worker) for seed in range(7, 12) for worker in range(16) for track in DEV]
    # One initial triple on each track for early integrity checks. Then longest tasks first.
    return jobs[:5] + sorted(jobs[5:], key=lambda j: -(3 if j[2] < 8 else 1) * meta[j[0]]["tas"][-1]["frames"])


def validate_dev(rows, job, archive):
    name, seed, worker = job
    arms = {r["scheme"]: r for r in rows}
    assert len(rows) == len(arms) == (3 if worker < 8 else 1)
    rel = arms["relaxed"]
    for r in rows:
        assert (r["track"], r["seed"], r["worker"]) == job and r["stream"] == 1000 * seed + worker
        assert r["base_ms"] == archive[*job, "standard"]["base_ms"]
        assert (r["finish_ms"] is not None) == (r["verified"] is True) == ("recording" in r)
        path = r["decisions"]
        assert path and [d["s"] for d in path] == list(range(0, len(path) * 1000, 1000))
        first = next((d["s"] for d in path if d["choices"][0] != d["choices"][1]), None)
        assert first == r["first_split"] == rel["first_split"]
        n = len(path) if first is None else first // 1000 + 1
        assert r["prefix_sha256"] == rel["prefix_sha256"] and path[:n] == rel["decisions"][:n]
        if first is None or r["scheme"] == "standard":
            assert signature(r) == signature(archive[*job, "standard"]), (job, r["scheme"], "standard mismatch")
        if first is None:
            assert r["path_sha256"] == rel["path_sha256"] and r.get("input_sha256") == rel.get("input_sha256")
    if all(d["choices"][1] == d["choices"][2] for d in rel["decisions"]):
        assert signature(rel) == signature(archive[*job, "single"]), (job, "single mismatch")
    if worker < 8:
        assert set(arms) == {"standard", "once", "relaxed"}


def path_for(phase, *job):
    return RAW / phase / ("-".join(map(str, job)) + ".json")


def dev_gate(rows, archive, manifest_hash, checks):
    assert Counter(r["scheme"] for r in rows) == {"standard": 200, "once": 200, "relaxed": 400}
    rel = [r for r in rows if r["scheme"] == "relaxed"]
    wins = [r for r in rel if gain(r) > gain(archive[r["track"], r["seed"], r["worker"], "standard"])]
    tracks = sorted({r["track"] for r in wins})
    splits = sum(r["first_split"] is not None for r in rel)
    return {
        "protocol_sha256": digest(PLAN),
        "manifest_sha256": manifest_hash,
        "verified_finishes": checks,
        "relaxed_passes": len(rel),
        "controlled_pairs": 200,
        "split_streams": splits,
        "strict_wins": len(wins),
        "winning_tracks": tracks,
        "worker_steps": sum(r["ticks"] for r in rows),
        "proceed": splits >= 40 and len(wins) >= 5 and len(tracks) >= 2,
    }


def run_dev(count):
    jobs = dev_jobs()
    fingerprint = manifest("dev", DEV, jobs)
    archive = controls()

    def load(job):
        data = read(path_for("dev", *job))
        assert data["manifest_sha256"] == fingerprint
        validate_dev(data["rows"], job, archive)
        return data["rows"]

    def run(*job):
        start = now()
        rows = node(JS, "dev", *job)
        data = {"rows": rows, "manifest_sha256": fingerprint, "start": start, "end": now()}
        try:
            validate_dev(rows, job, archive)
        except AssertionError:
            write(path_for("failed", *job), data)
            raise
        write(path_for("dev", *job), data)
        return sum(r["ticks"] for r in rows)

    todo = []
    for job in jobs:
        if path_for("dev", *job).exists():
            load(job)
        else:
            todo.append(job)
    print(now(), "sealed", fingerprint)
    launch(todo, count, run)
    assert manifest("dev", DEV, jobs) == fingerprint
    rows = [r for job in jobs for r in load(job)]
    checks = verify_finished(rows, count)
    gate = dev_gate(rows, archive, fingerprint, checks)
    assert gate["worker_steps"] <= 12_659_179_200
    write(OUT / "gate.json", gate)
    print(now(), gate)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=16)
    args = parser.parse_args()
    assert args.jobs > 0
    run_dev(args.jobs)
