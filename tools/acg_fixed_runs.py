"""Local, resumable acquisition for fixed offline PolyTrack studies.

Keep game recordings restricted to private, atomic job files. Never emit Node
stdout or stderr to the console, even on a validation failure.
"""
from __future__ import annotations

import concurrent.futures as futures
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
NODE = Path.home() / ".local/node/bin/node"
RAW = ROOT / "runs/research/acg-followup"
OUT = ROOT / "results/research/acg-followup"
DOC = ROOT / "docs/research/acg-followup"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write(path, data, *, private=True):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700 if private else 0o755)
    part = path.with_suffix(path.suffix + ".tmp")
    with part.open("w") as handle:
        os.fchmod(handle.fileno(), 0o600 if private else 0o644)
        json.dump(data, handle, allow_nan=False, sort_keys=True, separators=(",", ":"))
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    part.replace(path)


def node(script, payload, timeout=2400):
    proc = subprocess.run(
        ["nice", "-n", "8", str(NODE), str(script)], cwd=ROOT,
        input=json.dumps(payload, allow_nan=False), capture_output=True,
        timeout=timeout, text=True, check=True,
    )
    return json.loads(proc.stdout)


def baseline_files(tracks):
    meta = ROOT / "results/research/acg-audit/replay.json"
    cache = ROOT / ".cache/polytrack" / read(meta)["game"]
    return [
        Path(__file__), NODE, Path(sys.executable), Path(shutil.which("nice")), meta,
        *sorted((ROOT / "tools/polysim").glob("*.mjs")),
        *[p for p in cache.iterdir() if p.is_file()],
        *[cache / "tracks" / f"{t}.json" for t in tracks],
        *[ROOT / "runs/tas" / f"{t}.json" for t in tracks],
    ]


def make_manifest(study, jobs, files, **parameters):
    assert __debug__, "integrity checks require Python without -O"
    assert jobs and len(set(map(tuple, jobs))) == len(jobs)
    paths = sorted({Path(p).resolve() for p in files})
    version = subprocess.check_output([str(NODE), "--version"], text=True).strip()
    assert version == "v24.11.1"
    return dict(study=study, schedule=[list(job) for job in jobs], parameters=parameters,
                node=version, python=sys.version,
                git=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                files={str(p): sha(p) for p in paths})


class FixedStudy:
    """Serialized ledger and independent local child processes, one row per job."""

    def __init__(self, folder, manifest, target="results.json"):
        self.raw = RAW / folder
        self.target = OUT / folder / target
        self.plan = self.raw / "manifest.json"
        self.ledger = self.raw / "dispatch.json"
        self.manifest = manifest
        self.jobs = [tuple(x) for x in manifest["schedule"]]
        self.stamps = {p: self._stat(p) for p in manifest["files"]}

    @staticmethod
    def _stat(path):
        s = os.stat(path)
        return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns

    def check(self, full=False):
        assert read(self.plan) == self.manifest, "local manifest mismatch"
        for path, digest in self.manifest["files"].items():
            if full or self._stat(path) != self.stamps[path]:
                assert sha(path) == digest, "sealed input changed"
        return sha(self.plan)

    def seal(self):
        assert not self.target.exists()
        self.raw.mkdir(parents=True, exist_ok=False, mode=0o700)
        self.raw.chmod(0o700)
        write(self.plan, self.manifest)
        seal = self.check(full=True)
        write(self.ledger, dict(started=now(), manifest_sha256=seal, completed=False,
                               jobs=[dict(job=job, status="pending") for job in self.jobs]))
        print("Sealed", len(self.jobs), "jobs,", len(self.manifest["files"]), "named files,", seal)

    def row_path(self, i):
        return self.raw / f"job-{i:04d}.json"

    def _perform(self, i, acquire, validate, seal):
        assert self.check() == seal
        assert not self.row_path(i).exists()
        job = self.jobs[i]
        start = time.monotonic()
        data = acquire(job)
        private = dict(job=job, manifest_sha256=seal, data=data)
        write(self.row_path(i), private)
        reduced = validate(job, data)
        self._validate_public(reduced)
        return sha(self.row_path(i)), round((time.monotonic() - start) * 1000)

    @staticmethod
    def _validate_public(obj):
        if isinstance(obj, dict):
            assert not {"recording", "recordings", "keys", "tape", "controls", "trackData"} & obj.keys()
            for value in obj.values():
                FixedStudy._validate_public(value)
        elif isinstance(obj, (tuple, list)):
            for value in obj:
                FixedStudy._validate_public(value)
        elif isinstance(obj, str):
            assert len(obj) < 1024, "unexpected long string in reduced data"

    def _recover(self, status, seal, validate):
        assert status["manifest_sha256"] == seal and not status["completed"]
        assert [x["job"] for x in status["jobs"]] == self.manifest["schedule"]
        for i, entry in enumerate(status["jobs"]):
            if entry["status"] == "pending":
                assert not self.row_path(i).exists()
                continue
            assert entry["status"] == "completed", "inspect interrupted or errored jobs before restarting"
            assert sha(self.row_path(i)) == entry["private_sha256"]
            row = read(self.row_path(i))
            assert row["job"] == entry["job"] and row["manifest_sha256"] == seal
            validate(self.jobs[i], row["data"])

    def run(self, acquire, validate, audit, workers=1):
        assert workers in range(1, 17)
        assert workers <= self.manifest["parameters"]["max_workers"]
        with (self.raw / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self._run(acquire, validate, audit, workers)

    def _run(self, acquire, validate, audit, workers):
        assert not self.target.exists(), "result already present"
        seal = self.check(full=True)
        status = read(self.ledger)
        self._recover(status, seal, validate)
        entries = status["jobs"]
        todo = iter(i for i, e in enumerate(entries) if e["status"] == "pending")
        active, errors = {}, []
        done = sum(1 for x in entries if x["status"] == "completed")
        print(now(), len(entries) - done, "pending,", workers, "workers", flush=True)
        with futures.ThreadPoolExecutor(max_workers=workers) as executor:
            while True:
                pause = (self.raw / "pause").exists()
                while not errors and not pause and len(active) < workers and (i := next(todo, None)) is not None:
                    entries[i].update(status="running", started=now())
                    write(self.ledger, status)
                    active[executor.submit(self._perform, i, acquire, validate, seal)] = i
                if not active:
                    break
                finished, _ = futures.wait(active, return_when=futures.FIRST_COMPLETED)
                for future in finished:
                    i = active.pop(future)
                    try:
                        digest, elapsed = future.result()
                    except Exception as exc:
                        errors.append(exc)
                        entries[i].update(status="technical_error", error_type=type(exc).__name__, ended=now())
                        if isinstance(exc, subprocess.CalledProcessError):
                            write(self.raw / f"error-{i:04d}.json",
                                  dict(returncode=exc.returncode, stderr=exc.stderr))
                        print(now(), "technical stop", i, type(exc).__name__, flush=True)
                    else:
                        entries[i].update(status="completed", private_sha256=digest, wall_ms=elapsed, ended=now())
                        done += 1
                        if done % 10 == 0 or done == len(entries):
                            print(now(), done, "/", len(entries), flush=True)
                    write(self.ledger, status)
        if errors:
            raise errors[0]
        if done != len(entries):
            print("Dispatch paused after", done, "complete jobs.")
            return
        assert self.check(full=True) == seal
        self._recover(status, seal, validate)
        rows = []
        for i, entry in enumerate(entries):
            data = read(self.row_path(i))["data"]
            reduced = validate(self.jobs[i], data)
            self._validate_public(reduced)
            rows.append(dict(job=entry["job"], status=entry["status"], wall_ms=entry["wall_ms"], **reduced))
        audit(rows)
        output = dict(study=self.manifest["study"], manifest_sha256=seal, completed=True,
                      parameters=self.manifest["parameters"], jobs=rows)
        write(self.target, output, private=False)
        status.update(completed=True, ended=now(), result_sha256=sha(self.target))
        write(self.ledger, status)
        print("Verified and saved", len(rows), "jobs.", sha(self.target), flush=True)
