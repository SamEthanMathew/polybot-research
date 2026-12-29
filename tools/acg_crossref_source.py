"""Run two fixed forced-prefix feasibility attempts; private recordings stay local."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "runs/research/acg-followup/crossref/source"
PUBLIC = ROOT / "results/research/acg-followup/crossref/source.json"
PLAN = ROOT / "docs/research/acg-followup/crossref/source-protocol.md"
DRIVER = ROOT / "tools/acg_crossref_source.mjs"
NODE = Path.home() / ".local/node/bin/node"
SCHEDULE = (("desert-3", 720000000), ("winter-1", 720001000))
CAP = 12_000_000


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text())


def write(path, data, private=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".part")
    temporary.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n")
    if private:
        temporary.chmod(0o600)
    temporary.replace(path)


def prepare():
    prior = list((ROOT / "tools").glob("acg*.py")) + list((ROOT / "tools/polysim").glob("acg*.mjs"))
    prior += list((ROOT / "results/research/acg-exchange/provenance").glob("*manifest.json"))
    prior += list((ROOT / "runs/research/acg-extension").glob("*manifest.json"))
    prior = [p for p in prior if p.resolve() != Path(__file__).resolve()]
    for path in prior:
        for _, stream in SCHEDULE:
            assert str(stream).encode() not in path.read_bytes(), f"stream appears in {path}"
    cache = ROOT / ".cache/polytrack/0.6.3"
    files = [
        PLAN,
        DRIVER,
        Path(__file__).resolve(),
        ROOT / "tools/acg_crossref_source_core.mjs",
        ROOT / "tests/test_acg_crossref_source.mjs",
        ROOT / "tools/acg_independent_pair.mjs",
        ROOT / "tools/acg_independent_recovery.mjs",
        ROOT / "results/research/acg-audit/replay.json",
        ROOT / "results/research/acg-followup/independent/source-generation.json",
        NODE,
        Path(sys.executable).resolve(),
        *sorted((ROOT / "tools/polysim").glob("*.mjs")),
        *(
            cache / p
            for p in (
                "init.json",
                "manifest.json",
                "polytrack_physics.js",
                "polytrack_physics.wasm",
                "simulation_worker.bundle.js",
                "tracks/winter-1.json",
                "tracks/desert-3.json",
            )
        ),
        *(ROOT / f"runs/tas/{name}.json" for name, _ in SCHEDULE),
    ]
    files = sorted(set(p.resolve() for p in files))
    hashes = {str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p): digest(p) for p in files}
    node_version = subprocess.check_output([str(NODE), "--version"], text=True).strip()
    assert node_version == "v24.11.1"
    manifest = {
        "study": "adaptive exploratory forced-prefix source feasibility",
        "schedule": [list(k) for k in SCHEDULE],
        "forced_window": [500, 520],
        "release": 1000,
        "final_allowance_ms": 2000,
        "budget": CAP,
        "hashes": hashes,
        "node": node_version,
        "python": platform.python_version(),
        "git_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
    }
    assert manifest["git_revision"] == "81522d328dadf1003bddf2a1678400949f2de0d9"
    return manifest


def validate(row, job):
    name, stream = job
    assert (row["track"], row["stream"]) == job
    assert row["terminal"] in ("finish", "no_candidate", "limit", "budget")
    assert row["forced_changed_ticks"] == 20 and row["prefix_ticks"] == 1000
    assert row["ticks"] <= row["cap"] == CAP
    assert row["ticks"] == row["base_ms"] + 1000 + sum(d["steps"] for d in row["path"])
    assert (row["terminal"] == "finish") == (row["finish_ms"] is not None) == (row["verified"] is True)
    assert (row["finish_ms"] is not None) == ("recording" in row)
    assert row["finish_ms"] is None or 3000 < row["finish_ms"] <= row["base_ms"] + 2000
    assert len(row["source_sha256"]) == len(row["forced_prefix_sha256"]) == 64
    if row["finish_ms"] is not None:
        assert row["first_changed"] == 500 and row["equal_source_prefixes"] is not None
        assert len(row["input_sha256"]) == len(row["prefix_sha256"]) == 64
    for n, d in enumerate(row["path"]):
        assert d["a"] == 1000 + 1000 * n and -1 <= d["index"] <= 128 and d["steps"] > 0


def main():
    os.chdir(ROOT)
    manifest = prepare()
    PRIVATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    PRIVATE.chmod(0o700)
    manifest_path = PRIVATE / "manifest.json"
    if manifest_path.exists():
        assert read(manifest_path) == manifest, "sealed inputs changed after dispatch"
    else:
        assert not PUBLIC.exists(), "existing public pilot requires investigation"
        write(manifest_path, manifest, True)
    seal = digest(manifest_path)
    output = (
        read(PUBLIC)
        if PUBLIC.exists()
        else {
            "protocol": "adaptive-forced-prefix-source-feasibility",
            "completed": False,
            "manifest_sha256": seal,
            "jobs": [dict(track=name, stream=stream, status="pending") for name, stream in SCHEDULE],
        }
    )
    assert output["manifest_sha256"] == seal
    for task, record in zip(SCHEDULE, output["jobs"], strict=True):
        assert (record["track"], record["stream"]) == task
        if record["status"] == "completed":
            assert (PRIVATE / f"{task[0]}.json").exists()
            continue
        assert record["status"] == "pending", "interrupted or invalid job requires inspection"
        assert prepare() == manifest and digest(manifest_path) == seal
        record["status"] = "running"
        write(PUBLIC, output)
        start = time.monotonic()
        try:
            proc = subprocess.run(
                ["nice", "-n", "8", str(NODE), str(DRIVER), "generate", task[0]],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=True,
                timeout=1800,
            )
            raw = json.loads(proc.stdout)
            write(PRIVATE / f"{task[0]}.json", raw, True)
            validate(raw, task)
            strict = None
            if raw["finish_ms"] is not None:
                chk = subprocess.run(
                    ["nice", "-n", "8", str(NODE), str(DRIVER), "verify", task[0]],
                    cwd=ROOT,
                    input=json.dumps(raw),
                    capture_output=True,
                    text=True,
                    check=True,
                    timeout=300,
                )
                strict = json.loads(chk.stdout)
                assert strict["fresh_process_verified"]
            reduced = {k: v for k, v in raw.items() if k != "recording"}
            reduced["fresh_process_verified"] = bool(strict)
            reduced["qualifying_distinct_prefix"] = bool(strict) and not any(raw["equal_source_prefixes"])
            reduced["eligibility_reason"] = (
                "distinct_from_imported_tas"
                if reduced["qualifying_distinct_prefix"]
                else "no_verified_finish"
                if not strict
                else "matches_imported_tas"
            )
            reduced["fresh_check"] = strict
            record.update(reduced, status="completed", total_wall_ms=round(1000 * (time.monotonic() - start)))
            write(PUBLIC, output)
            print("Completed fixed source job", task[0], flush=True)
        except Exception as error:
            record.update(status="technical_error", error_type=type(error).__name__)
            write(PUBLIC, output)
            write(PRIVATE / f"{task[0]}-error.json", {"error": repr(error)}, True)
            print("Technical integrity error; dispatch stopped", file=sys.stderr, flush=True)
            raise
    assert prepare() == manifest and digest(manifest_path) == seal
    output["completed"] = True
    write(PUBLIC, output)
    print("Completed both fixed forced-prefix source jobs.", flush=True)


if __name__ == "__main__":
    main()
