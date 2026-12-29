"""Run the fixed, offline two-job source-generation pilot with one worker."""

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "runs/research/acg-followup/independent/source-generation"
PUBLIC = ROOT / "results/research/acg-followup/independent/source-generation.json"
PLAN = ROOT / "docs/research/acg-followup/independent/source-generation-plan.md"
DRIVER = ROOT / "tools/acg_independent_generate.mjs"
SCHEDULE = [("desert-3", 410000000), ("winter-1", 410001000)]
NODE = Path.home() / ".local/node/bin/node"


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic(path, obj, private=False):
    temporary = path.with_suffix(path.suffix + ".part")
    temporary.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n")
    if private:
        temporary.chmod(0o600)
    temporary.replace(path)


def main():
    os.chdir(ROOT)
    assert not PRIVATE.exists() and not PUBLIC.exists(), "pilot already started; inspect its ledger"
    PRIVATE.mkdir(parents=True, mode=0o700)
    PRIVATE.chmod(0o700)
    PUBLIC.parent.mkdir(parents=True, exist_ok=True)
    runtime = subprocess.check_output([NODE, "--version"], text=True).strip()
    audit = ROOT / "results/research/acg-audit/replay.json"
    manifest = ROOT / "results/research/acg-exchange/provenance/transfer-manifest.json"
    assert runtime == read(audit)["node"] == "v24.11.1"
    prior = read(manifest)["conditions"]["sha256"]
    for track, _ in SCHEDULE:
        name = f"runs/tas/{track}.json"
        assert digest(ROOT / name) == prior[name]
    old_paths = list((ROOT / "tools").glob("acg*.py"))
    old_paths += list((ROOT / "tools/polysim").glob("acg*.mjs"))
    old_paths += list((ROOT / "results/research/acg-exchange/provenance").glob("*manifest.json"))
    old_paths += list((ROOT / "runs/research/acg-extension").glob("*manifest.json"))
    old_paths = [p for p in old_paths if "acg_independent_" not in p.name]
    for path in old_paths:
        content = path.read_bytes()
        for _, stream in SCHEDULE:
            assert str(stream).encode() not in content, f"stream appears in {path}"
    inputs = [PLAN, DRIVER, Path(__file__).resolve(), audit, manifest, NODE]
    inputs += sorted((ROOT / "tools/polysim").glob("*.mjs"))
    inputs += [ROOT / f"runs/tas/{t}.json" for t, _ in SCHEDULE]
    files = {str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p): digest(p) for p in inputs}
    seal = {"node": runtime, "schedule": SCHEDULE, "sha256": files}
    atomic(PRIVATE / "manifest.json", seal, True)
    rows = [dict(track=t, stream=s, status="pending") for t, s in SCHEDULE]
    report = {"protocol": "source-generation-engineering-pilot", "manifest_sha256": digest(PRIVATE / "manifest.json"),
              "schedule": SCHEDULE, "rows": rows, "completed": False}
    atomic(PUBLIC, report)
    print("Sealed pilot schedule; two sequential offline attempts.", flush=True)
    for row in rows:
        for name, expected in files.items():
            path = Path(name)
            assert digest(path if path.is_absolute() else ROOT / path) == expected, name
        name = row["track"]
        row["status"] = "running"
        atomic(PUBLIC, report)
        start = time.monotonic()
        try:
            job = subprocess.run(["nice", "-n", "8", NODE, DRIVER, "generate", name],
                                 capture_output=True, text=True, check=True, timeout=1800)
            private = json.loads(job.stdout)
            assert private["track"] == name and private["stream"] == row["stream"]
            atomic(PRIVATE / f"{name}.json", private, True)
            fresh = False
            if private["finish_ms"] is not None:
                check = subprocess.run(["nice", "-n", "8", NODE, DRIVER, "verify", name],
                                       input=json.dumps(private), capture_output=True, text=True,
                                       check=True, timeout=300)
                verify = json.loads(check.stdout)
                assert verify == {"verified": True, "input_sha256": private["input_sha256"]}
                fresh = True
            reduced = {k: v for k, v in private.items() if k != "recording"}
            reasons = []
            if private["finish_ms"] is None:
                reasons.append("no_finish")
            elif any(private["equal_source_prefixes"]):
                reasons.append("prefix_matches_imported_source")
            reduced.update(status="completed", fresh_process_verified=fresh, eligible=not reasons,
                           exclusion_reasons=reasons, total_wall_ms=round((time.monotonic() - start) * 1000))
            row.update(reduced)
            atomic(PUBLIC, report)
            print(name, "completed; eligible:", row["eligible"], "steps:", row["ticks"], flush=True)
        except Exception as exc:
            row.update(status="technical_error", error_type=type(exc).__name__)
            atomic(PUBLIC, report)
            atomic(PRIVATE / f"{name}-error.json", {"error": repr(exc)}, True)
            print(name, "technical error; no further jobs dispatched:", type(exc).__name__, file=sys.stderr)
            raise
    report["completed"] = True
    atomic(PUBLIC, report)


if __name__ == "__main__":
    main()
