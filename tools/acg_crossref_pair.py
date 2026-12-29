"""Run four fixed paired-continuation arms from derived references, offline."""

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
PRIVATE = ROOT / "runs/research/acg-followup/crossref/pairs"
PUBLIC = ROOT / "results/research/acg-followup/crossref/pairs.json"
PLAN = ROOT / "docs/research/acg-followup/crossref/pair-protocol.md"
DRIVER = ROOT / "tools/acg_crossref_pair.mjs"
CHECK = ROOT / "tools/acg_crossref_pair_check.mjs"
NODE = Path.home() / ".local/node/bin/node"
SOURCES = ROOT / "results/research/acg-followup/crossref/source.json"
SOURCE_AUDIT = ROOT / "results/research/acg-followup/crossref/source-audit.json"
SCHEDULE = [
    (name, arm, stream)
    for name, stream in (("desert-3", 740000000), ("winter-1", 740001000))
    for arm in ("standard", "once")
]
CAP = 12_000_000


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text())


def write(path, data, private=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".part")
    temp.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n")
    if private:
        temp.chmod(0o600)
    temp.replace(path)


def prepare():
    sources, audit = read(SOURCES), read(SOURCE_AUDIT)
    assert sources["completed"] and len(sources["jobs"]) == 2
    assert audit["attempts"] == 2 and audit["qualifying_distinct_prefixes"] == 2
    assert audit["pilot_sha256"] == digest(SOURCES)
    for name in ("desert-3", "winter-1"):
        row = next(r for r in sources["jobs"] if r["track"] == name)
        checked = next(r for r in audit["jobs"] if r["track"] == name)
        raw = read(ROOT / f"runs/research/acg-followup/crossref/source/{name}.json")
        assert row["status"] == "completed" and row["verified"] and row["fresh_process_verified"]
        assert row["qualifying_distinct_prefix"] and checked["qualifying_distinct_prefix"]
        assert checked["independent_replay"]["fresh_process_verified"]
        assert (raw["finish_ms"], raw["input_sha256"], raw["prefix_sha256"]) == (
            row["finish_ms"],
            row["input_sha256"],
            row["prefix_sha256"],
        )
    prior = list((ROOT / "tools").glob("acg*.py")) + list((ROOT / "tools/polysim").glob("acg*.mjs"))
    prior += list((ROOT / "results/research/acg-exchange/provenance").glob("*manifest.json"))
    prior += list((ROOT / "runs/research/acg-extension").glob("*manifest.json"))
    for path in (p for p in prior if p.resolve() != Path(__file__).resolve()):
        for stream in (740000000, 740001000):
            assert str(stream).encode() not in path.read_bytes(), f"stream appears in {path}"
    cache = ROOT / ".cache/polytrack/0.6.3"
    files = [
        PLAN,
        DRIVER,
        CHECK,
        Path(__file__).resolve(),
        SOURCES,
        SOURCE_AUDIT,
        ROOT / "tools/acg_crossref_pair_core.mjs",
        ROOT / "tools/acg_crossref_pair_env.mjs",
        ROOT / "tools/acg_crossref_pair_observer.mjs",
        ROOT / "tests/test_acg_crossref_pair.mjs",
        ROOT / "tools/acg_independent_pair.mjs",
        ROOT / "results/research/acg-audit/replay.json",
        ROOT / "runs/research/acg-followup/crossref/source/desert-3.json",
        ROOT / "runs/research/acg-followup/crossref/source/winter-1.json",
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
    ]
    files = sorted(set(p.resolve() for p in files))
    hashes = {str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p): digest(p) for p in files}
    node_version = subprocess.check_output([str(NODE), "--version"], text=True).strip()
    assert node_version == "v24.11.1"
    manifest = {
        "study": "adaptive exploratory paired-continuation feasibility on derived references",
        "schedule": [list(k) for k in SCHEDULE],
        "budget_per_arm": CAP,
        "hashes": hashes,
        "node": node_version,
        "python": platform.python_version(),
        "git_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
    }
    assert manifest["git_revision"] == "81522d328dadf1003bddf2a1678400949f2de0d9"
    return sources, manifest


def validate(row, task, sources):
    name, arm, stream = task
    reference = next(r for r in sources["jobs"] if r["track"] == name)
    assert (row["track"], row["arm"], row["stream"]) == task
    assert row["base_ms"] == reference["finish_ms"] and row["budget"] == CAP and row["ticks"] <= CAP
    assert row["terminal"] in ("finish", "no_candidate", "limit", "budget")
    assert (row["terminal"] == "finish") == (row["finish_ms"] is not None) == (row["verified"] is True)
    assert (row["finish_ms"] is not None) == ("recording" in row)
    assert row["finish_ms"] is None or row["finish_ms"] <= row["base_ms"] + 300
    assert len(row["prefix_sha256"]) == len(row["path_sha256"]) == 64
    for i, decision in enumerate(row["decisions"]):
        assert decision["s"] == i * 1000 and len(decision["winners"]) == len(decision["choices"]) == 5
        assert -1 <= decision["selected"] <= 128 and 0 <= decision["gated"] <= 129
        assert decision["draws"] > (row["decisions"][i - 1]["draws"] if i else 0)


def main():
    os.chdir(ROOT)
    sources, manifest = prepare()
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
            "protocol": "adaptive-paired-continuations-on-derived-forced-prefix-sources",
            "completed": False,
            "manifest_sha256": seal,
            "jobs": [dict(track=n, arm=a, stream=s, status="pending") for n, a, s in SCHEDULE],
            "pairs": [],
        }
    )
    assert output["manifest_sha256"] == seal
    for task, record in zip(SCHEDULE, output["jobs"], strict=True):
        assert [record[k] for k in ("track", "arm", "stream")] == list(task)
        if record["status"] == "completed":
            assert (PRIVATE / f"{task[0]}-{task[1]}.json").exists()
            continue
        assert record["status"] == "pending", "interrupted or invalid job requires inspection"
        assert prepare()[1] == manifest and digest(manifest_path) == seal
        record["status"] = "running"
        write(PUBLIC, output)
        start = time.monotonic()
        try:
            proc = subprocess.run(
                ["nice", "-n", "8", str(NODE), str(DRIVER), task[0], task[1]],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=True,
                timeout=1800,
            )
            raw = json.loads(proc.stdout)
            write(PRIVATE / f"{task[0]}-{task[1]}.json", raw, True)
            validate(raw, task, sources)
            strict = None
            if raw["finish_ms"] is not None:
                chk = subprocess.run(
                    ["nice", "-n", "8", str(NODE), str(CHECK), "verify", task[0]],
                    cwd=ROOT,
                    input=json.dumps(raw),
                    capture_output=True,
                    text=True,
                    check=True,
                    timeout=300,
                )
                strict = json.loads(chk.stdout)
                assert strict["fresh_process_verified"] and strict["input_sha256"] == raw["input_sha256"]
            reduced = {k: v for k, v in raw.items() if k != "recording"}
            record.update(
                reduced,
                status="completed",
                fresh_process_verified=bool(strict),
                strict_checkpoint_audit=strict,
                total_wall_ms=round(1000 * (time.monotonic() - start)),
            )
            write(PUBLIC, output)
            print("Completed fixed continuation arm", task[0], task[1], flush=True)
            if strict and strict["strict_violations"]:
                output["stopped_reason"] = "strict_checkpoint_violation"
                write(PUBLIC, output)
                raise RuntimeError("strict checkpoint violation; dispatch stopped")
            if task[1] == "once":
                rows = [read(PRIVATE / f"{task[0]}-{arm}.json") for arm in ("standard", "once")]
                check = subprocess.run(
                    ["nice", "-n", "8", str(NODE), str(CHECK), "assess", task[0]],
                    cwd=ROOT,
                    input=json.dumps(rows),
                    capture_output=True,
                    text=True,
                    check=True,
                    timeout=300,
                )
                assessed = json.loads(check.stdout)
                assert assessed["track"] == task[0]
                output["pairs"].append(assessed)
                write(PUBLIC, output)
                print("Assessed fixed source", task[0], flush=True)
        except Exception as error:
            if record["status"] != "completed":
                record.update(status="technical_error", error_type=type(error).__name__)
            write(PUBLIC, output)
            write(PRIVATE / f"{task[0]}-{task[1]}-error.json", {"error": repr(error)}, True)
            print("Technical integrity error; dispatch stopped", file=sys.stderr, flush=True)
            raise
    assert len(output["pairs"]) == 2 and prepare()[1] == manifest and digest(manifest_path) == seal
    output["completed"] = True
    write(PUBLIC, output)
    print("Completed the fixed four-arm pair feasibility schedule.", flush=True)


if __name__ == "__main__":
    main()
