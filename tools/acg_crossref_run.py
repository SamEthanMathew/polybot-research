"""Run the fixed adaptive crossed-reference pilot; raw recordings stay private."""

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
PRIVATE = ROOT / "runs/research/acg-followup/crossref"
PUBLIC = ROOT / "results/research/acg-followup/crossref/pilot.json"
PLAN = ROOT / "docs/research/acg-followup/crossref/protocol.md"
DRIVER = ROOT / "tools/acg_crossref_run.mjs"
CHECK = ROOT / "tools/acg_independent_pair_check.mjs"
NODE = Path.home() / ".local/node/bin/node"
PAIR = ROOT / "results/research/acg-followup/independent/paired-feasibility.json"
PRIOR = ROOT / "results/research/acg-followup/independent/recovery.json"
SCHEDULE = [(receiver, mode) for receiver in ("standard", "once") for mode in ("own", "exchange")]
REFERENCES = ("original", "once")
CAP = 8_000_000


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
    pair_data = read(PAIR)
    assert pair_data["completed"] and len(pair_data["pairs"]) == 2
    pair = next(r for r in pair_data["pairs"] if r["track"] == "winter-1")
    excluded = next(r for r in pair_data["pairs"] if r["track"] == "desert-3")
    assert pair["eligible"] and pair["pair"]["b"] == 2000 and not excluded["eligible"]
    assert excluded["exclusion_reasons"] == ["once_no_finish"]
    previous = read(PRIOR)
    assert previous["completed"] and len(previous["jobs"]) == 8
    paths = {
        arm: ROOT / f"runs/research/acg-followup/independent/paired-feasibility/winter-1-{arm}.json"
        for arm in ("standard", "once")
    }
    inputs = {arm: read(path) for arm, path in paths.items()}
    for arm in inputs:
        old = next(r for r in pair_data["jobs"] if r["track"] == "winter-1" and r["arm"] == arm)
        assert old["fresh_process_verified"] and old["strict_checkpoint_audit"]["strict_violations"] == []
        assert (inputs[arm]["finish_ms"], inputs[arm]["input_sha256"]) == (old["finish_ms"], old["input_sha256"])
    assert inputs["once"]["finish_ms"] == 17195
    cache = ROOT / ".cache/polytrack/0.6.3"
    files = [
        PLAN,
        DRIVER,
        Path(__file__).resolve(),
        CHECK,
        ROOT / "tools/acg_independent_pair.mjs",
        ROOT / "tools/acg_independent_recovery.mjs",
        ROOT / "tests/test_acg_crossref_core.mjs",
        PAIR,
        PRIOR,
        ROOT / "results/research/acg-audit/replay.json",
        ROOT / "results/research/acg-followup/independent/source-generation.json",
        ROOT / "results/research/acg-followup/independent/crossing-audit-winter-1.json",
        ROOT / "runs/research/acg-followup/independent/source-generation/winter-1.json",
        *paths.values(),
        NODE,
        Path(sys.executable).resolve(),
        *(
            cache / p
            for p in (
                "init.json",
                "manifest.json",
                "polytrack_physics.js",
                "polytrack_physics.wasm",
                "simulation_worker.bundle.js",
                "tracks/winter-1.json",
            )
        ),
        *sorted((ROOT / "tools/polysim").glob("*.mjs")),
    ]
    files = sorted(set(p.resolve() for p in files))
    hashes = {str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p): digest(p) for p in files}
    node_version = subprocess.check_output([str(NODE), "--version"], text=True).strip()
    assert node_version == "v24.11.1"
    manifest = {
        "study": "adaptive exploratory crossed-reference feasibility",
        "schedule": [list(k) for k in SCHEDULE],
        "references": list(REFERENCES),
        "h": 3000,
        "budget_per_arm": CAP,
        "stream": 610000000,
        "hashes": hashes,
        "node": node_version,
        "python": platform.python_version(),
        "git_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
    }
    assert manifest["git_revision"] == "81522d328dadf1003bddf2a1678400949f2de0d9"
    return pair, inputs, previous, manifest


def validate(result, task, pair):
    receiver, mode = task
    assert [result[k] for k in ("track", "seed", "worker", "b", "h", "receiver", "mode", "stream", "base_ms")] == [
        "winter-1",
        510001,
        0,
        2000,
        3000,
        receiver,
        mode,
        610000000,
        16977,
    ]
    assert result["deadline_ms"] == 17277 and result["setup_ticks"] == 16977 + 17195 + result["handoff"]["frame"]
    assert [r["reference"] for r in result["arms"]] == list(REFERENCES)
    assert result["handoff"]["prefix_sha256"] == pair["pair"][f"{receiver}_prefix_sha256"]
    assert all(len(result["handoff"][k]) == 64 for k in ("state_sha256", "memory_sha256", "lock_sha256"))
    for reference, row in zip(REFERENCES, result["arms"], strict=True):
        assert row["reference_ms"] == (16977 if reference == "original" else 17195)
        assert row["terminal"] in ("finish", "deadline", "no_candidate", "limit", "budget")
        assert row["ticks"] == row["setup_ticks"] + row["search_ticks"] <= row["budget"] == CAP
        assert row["reference_ticks"] == 16977 + 17195 and row["prefix_ticks"] == result["handoff"]["frame"]
        assert row["search_ticks"] == sum(p["steps"] for p in row["path"])
        assert (row["terminal"] == "finish") == (row["finish_ms"] is not None) == (row["verified"] is True)
        assert (row["finish_ms"] is not None) == ("recording" in row)
        assert row["finish_ms"] is None or row["finish_ms"] <= 17277
        if result["handoff"]["frame"] < 5000:
            assert row["terminal"] == "deadline" and not row["path"]
        for n, d in enumerate(row["path"]):
            assert d["a"] == 5000 + 1000 * n and -1 <= d["index"] <= 128 and d["steps"] > 0


def compare_baseline(case, previous):
    old = next(
        r
        for r in previous["jobs"]
        if r["h"] == 3000 and r["receiver"] == case["receiver"] and r["mode"] == case["mode"]
    )
    arm = case["arms"][0]
    checks = {k: arm[k] == old[k] for k in ("terminal", "finish_ms", "input_sha256")}
    checks["path"] = arm["path"] == old["path"]
    checks["prefix_sha256"] = case["handoff"]["prefix_sha256"] == old["prefix_sha256"]
    checks["lock_sha256"] = case["handoff"]["lock_sha256"] == old["lock_sha256"]
    checks["draws_at_release"] = arm["draws_at_release"] == old["draws"]
    return checks


def main():
    os.chdir(ROOT)
    pair, inputs, previous, manifest = prepare()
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
            "protocol": "adaptive-crossed-reference-winter-1",
            "completed": False,
            "manifest_sha256": seal,
            "cases": [dict(receiver=r, mode=m, status="pending") for r, m in SCHEDULE],
        }
    )
    assert output["manifest_sha256"] == seal
    pair_payload = dict(track="winter-1", seed=510001, worker=0, split=1000)
    for arm, row in inputs.items():
        pair_payload[arm] = {k: row[k] for k in ("finish_ms", "input_sha256", "recording")}
    for task, record in zip(SCHEDULE, output["cases"], strict=True):
        assert [record[k] for k in ("receiver", "mode")] == list(task)
        if record["status"] == "completed":
            assert (PRIVATE / f"{task[0]}-{task[1]}.json").exists()
            continue
        assert record["status"] == "pending", "interrupted or invalid case requires inspection before resume"
        assert prepare()[3] == manifest and digest(manifest_path) == seal
        record["status"] = "running"
        write(PUBLIC, output)
        start = time.monotonic()
        try:
            payload = dict(pair=pair_payload, receiver=task[0], mode=task[1])
            proc = subprocess.run(
                ["nice", "-n", "8", str(NODE), str(DRIVER)],
                cwd=ROOT,
                input=json.dumps(payload),
                capture_output=True,
                text=True,
                check=True,
                timeout=1800,
            )
            raw = json.loads(proc.stdout)
            write(PRIVATE / f"{task[0]}-{task[1]}.json", raw, True)
            validate(raw, task, pair)
            reduced = {k: v for k, v in raw.items() if k != "arms"}
            reduced["arms"] = []
            violations = []
            for arm in raw["arms"]:
                item = {k: v for k, v in arm.items() if k != "recording"}
                strict = None
                if arm["finish_ms"] is not None:
                    row = dict(track="winter-1", **arm)
                    chk = subprocess.run(
                        ["nice", "-n", "8", str(NODE), str(CHECK), "winter-1"],
                        cwd=ROOT,
                        input=json.dumps(row),
                        capture_output=True,
                        text=True,
                        check=True,
                        timeout=300,
                    )
                    strict = json.loads(chk.stdout)
                    assert strict["fresh_process_verified"]
                    violations.extend(strict["strict_violations"])
                item["fresh_process_verified"] = bool(strict)
                item["strict_checkpoint_audit"] = strict
                reduced["arms"].append(item)
            reduced["prior_original_reference_comparison"] = compare_baseline(reduced, previous)
            record.update(reduced, status="completed", total_wall_ms=round(1000 * (time.monotonic() - start)))
            write(PUBLIC, output)
            print("Completed fixed case", task[0], task[1], flush=True)
            if violations:
                output["stopped_reason"] = "strict_checkpoint_violation"
                write(PUBLIC, output)
                raise RuntimeError("strict checkpoint violation; dispatch stopped")
        except Exception as error:
            if record["status"] != "completed":
                record.update(status="technical_error", error_type=type(error).__name__)
            write(PUBLIC, output)
            write(PRIVATE / f"{task[0]}-{task[1]}-error.json", {"error": repr(error)}, True)
            print("Technical integrity error; dispatch stopped", file=sys.stderr, flush=True)
            raise
    assert prepare()[3] == manifest and digest(manifest_path) == seal
    output["completed"] = True
    write(PUBLIC, output)
    print("Completed all four fixed cases and eight reference arms.", flush=True)


if __name__ == "__main__":
    main()
