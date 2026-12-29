"""Run the fixed two-reference Standard/Once feasibility pilot sequentially."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "runs/research/acg-followup/independent/paired-feasibility"
PUBLIC = ROOT / "results/research/acg-followup/independent/paired-feasibility.json"
NODE = Path.home() / ".local/node/bin/node"
DRIVER = ROOT / "tools/acg_independent_pair.mjs"
AUDITOR = ROOT / "tools/acg_independent_pair_audit.mjs"
CHECKER = ROOT / "tools/acg_independent_pair_check.mjs"
PLAN = ROOT / "docs/research/acg-followup/independent/paired-feasibility-plan.md"
SCHEDULE = [("desert-3", 510000000), ("winter-1", 510001000)]


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_text())


def write(p, data, private=False):
    q = p.with_suffix(p.suffix + ".part")
    q.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n")
    if private:
        q.chmod(0o600)
    q.replace(p)


def main():
    os.chdir(ROOT)
    assert not PRIVATE.exists() and not PUBLIC.exists(), "existing pilot ledger requires inspection"
    assert subprocess.check_output([NODE, "--version"], text=True).strip() == "v24.11.1"
    prior = ROOT / "results/research/acg-followup/independent/source-generation.json"
    source = read(prior)
    assert source["completed"]
    private_sources = [ROOT / f"runs/research/acg-followup/independent/source-generation/{name}.json"
                       for name, _ in SCHEDULE]
    strict_audits = [ROOT / f"results/research/acg-followup/independent/crossing-audit-{name}.json"
                     for name, _ in SCHEDULE]
    for (track, _), path, audit in zip(SCHEDULE, private_sources, strict_audits, strict=True):
        row = next(x for x in source["rows"] if x["track"] == track)
        raw = read(path)
        assert row["verified"] and row["fresh_process_verified"]
        assert (row["finish_ms"], row["input_sha256"]) == (raw["finish_ms"], raw["input_sha256"])
        audit_row = read(audit)
        assert audit_row["strict_violations"] == []
        assert audit_row["hashes"][str(path.relative_to(ROOT))] == digest(path)
    old_paths = list((ROOT / "tools").glob("acg*.py"))
    old_paths += list((ROOT / "tools/polysim").glob("acg*.mjs"))
    old_paths += list((ROOT / "results/research/acg-exchange/provenance").glob("*manifest.json"))
    old_paths += list((ROOT / "runs/research/acg-extension").glob("*manifest.json"))
    old_paths = [p for p in old_paths if "acg_independent_pair" not in p.name]
    for path in old_paths:
        content = path.read_bytes()
        for _, stream in SCHEDULE:
            assert str(stream).encode() not in content, f"stream appears in {path}"
    inputs = [PLAN, DRIVER, AUDITOR, CHECKER, Path(__file__).resolve(), NODE, prior,
              ROOT / "results/research/acg-audit/replay.json", *private_sources, *strict_audits]
    inputs += sorted((ROOT / "tools/polysim").glob("*.mjs"))
    files = {str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p): digest(p) for p in inputs}
    PRIVATE.mkdir(parents=True, mode=0o700)
    PRIVATE.chmod(0o700)
    PUBLIC.parent.mkdir(parents=True, exist_ok=True)
    write(PRIVATE / "manifest.json", {"schedule": SCHEDULE, "sha256": files}, private=True)
    jobs = [dict(track=t, stream=s, arm=a, status="pending")
            for t, s in SCHEDULE for a in ("standard", "once")]
    output = {"protocol": "adaptive-paired-continuation-feasibility", "completed": False,
              "manifest_sha256": digest(PRIVATE / "manifest.json"), "jobs": jobs, "pairs": []}
    write(PUBLIC, output)
    for job in jobs:
        for name, expected in files.items():
            p = Path(name)
            assert digest(p if p.is_absolute() else ROOT / p) == expected, name
        track, arm = job["track"], job["arm"]
        job["status"] = "running"
        write(PUBLIC, output)
        started = time.monotonic()
        try:
            result = subprocess.run(["nice", "-n", "8", NODE, DRIVER, "arm", track, arm],
                                    capture_output=True, text=True, check=True, timeout=1800)
            raw = json.loads(result.stdout)
            assert (raw["track"], raw["scheme"], raw["stream"]) == (track, arm, job["stream"])
            write(PRIVATE / f"{track}-{arm}.json", raw, private=True)
            verified = False
            strict = None
            if raw["finish_ms"] is not None:
                validate = subprocess.run(["nice", "-n", "8", NODE, CHECKER, track],
                                          input=json.dumps(raw), capture_output=True, text=True,
                                          check=True, timeout=300)
                strict = json.loads(validate.stdout)
                verified = strict["fresh_process_verified"] is True
                assert verified
            reduced = {k: v for k, v in raw.items() if k != "recording"}
            job.update(reduced, status="completed", fresh_process_verified=verified, strict_checkpoint_audit=strict,
                       total_wall_ms=round(1000 * (time.monotonic() - started)))
            write(PUBLIC, output)
            print(track, arm, "completed; finished:", verified, flush=True)
            if strict and strict["strict_violations"]:
                output["stopped_reason"] = "strict_checkpoint_violation"
                write(PUBLIC, output)
                print(track, arm, "strict checkpoint violation; stopped further dispatch", flush=True)
                return
            if arm == "once":
                pair = [read(PRIVATE / f"{track}-{a}.json") for a in ("standard", "once")]
                validated = subprocess.run(["nice", "-n", "8", NODE, AUDITOR, track],
                                           input=json.dumps(pair), capture_output=True, text=True,
                                           check=True, timeout=300)
                output["pairs"].append(json.loads(validated.stdout))
                write(PUBLIC, output)
        except Exception as exc:
            job.update(status="technical_error", error_type=type(exc).__name__)
            write(PUBLIC, output)
            write(PRIVATE / f"{track}-{arm}-error.json", {"error": repr(exc)}, private=True)
            print(track, arm, "technical error; no more jobs dispatched", file=sys.stderr)
            raise
    output["completed"] = True
    write(PUBLIC, output)


if __name__ == "__main__":
    main()
