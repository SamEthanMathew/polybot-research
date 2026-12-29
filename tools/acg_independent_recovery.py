"""Run the eight fixed one-pair offline recovery conditions sequentially."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "runs/research/acg-followup/independent/recovery"
PUBLIC = ROOT / "results/research/acg-followup/independent/recovery.json"
NODE = Path.home() / ".local/node/bin/node"
DRIVER = ROOT / "tools/acg_independent_recovery.mjs"
CHECK = ROOT / "tools/acg_independent_pair_check.mjs"
PLAN = ROOT / "docs/research/acg-followup/independent/recovery-plan.md"
PAIRED = ROOT / "results/research/acg-followup/independent/paired-feasibility.json"
TRACK, STREAM, SEED, WORKER, SPLIT = "winter-1", 610000000, 510001, 0, 1000
SCHEDULE = [(h, receiver, mode) for h in (3000, 8000) for receiver in ("standard", "once")
            for mode in ("own", "exchange")]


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


def validate(row, task, pair, inputs):
    h, receiver, mode = task
    assert [row[k] for k in ("track", "seed", "worker", "receiver", "h", "mode", "control", "stream")] == [
        TRACK, SEED, WORKER, receiver, h, mode, False, STREAM]
    assert row["base_ms"] == 16977 and row["b"] == 2000
    assert row["prefix_sha256"] == pair["pair"][f"{receiver}_prefix_sha256"]
    assert row["terminal"] in ("finish", "deadline", "limit", "no_candidate")
    assert (row["finish_ms"] is not None) == (row["verified"] is True) == ("recording" in row)
    assert (row["terminal"] == "finish") == (row["finish_ms"] is not None)
    assert (row["terminal"] == "deadline") == (row["release"] is None) == (not row["path"])
    assert 2000 <= row["prefix_ticks"] <= 2000 + h
    assert row["ticks"] == 16977 + row["prefix_ticks"] + sum(d["steps"] for d in row["path"])
    assert all(d["a"] == 2000 + h + i * 1000 for i, d in enumerate(row["path"]))
    assert row["finish_ms"] is None or row["finish_ms"] <= 16977 + 300
    assert inputs[receiver]["finish_ms"] > 2000 + h


def main():
    os.chdir(ROOT)
    assert not PRIVATE.exists() and not PUBLIC.exists(), "existing recovery ledger requires inspection"
    assert subprocess.check_output([NODE, "--version"], text=True).strip() == "v24.11.1"
    previous = read(PAIRED)
    assert previous["completed"] and len(previous["pairs"]) == 2
    pair = next(p for p in previous["pairs"] if p["track"] == TRACK)
    excluded = next(p for p in previous["pairs"] if p["track"] == "desert-3")
    assert pair["eligible"] and pair["pair"]["b"] == 2000
    assert not excluded["eligible"] and excluded["exclusion_reasons"] == ["once_no_finish"]
    paths = {arm: ROOT / f"runs/research/acg-followup/independent/paired-feasibility/{TRACK}-{arm}.json"
             for arm in ("standard", "once")}
    inputs = {arm: read(p) for arm, p in paths.items()}
    for arm, row in inputs.items():
        old = next(j for j in previous["jobs"] if j["track"] == TRACK and j["arm"] == arm)
        assert old["fresh_process_verified"] and old["strict_checkpoint_audit"]["strict_violations"] == []
        assert (row["finish_ms"], row["input_sha256"]) == (old["finish_ms"], old["input_sha256"])
    prior = list((ROOT / "tools").glob("acg*.py")) + list((ROOT / "tools/polysim").glob("acg*.mjs"))
    prior += list((ROOT / "results/research/acg-exchange/provenance").glob("*manifest.json"))
    prior += list((ROOT / "runs/research/acg-extension").glob("*manifest.json"))
    prior = [p for p in prior if "acg_independent_recovery" not in p.name]
    for p in prior:
        assert str(STREAM).encode() not in p.read_bytes(), f"stream appears in {p}"
    extra = [ROOT / "tools/acg_independent_pair.mjs", CHECK,
             ROOT / "runs/research/acg-followup/independent/source-generation/winter-1.json",
             ROOT / "results/research/acg-followup/independent/source-generation.json",
             ROOT / "results/research/acg-followup/independent/crossing-audit-winter-1.json"]
    files = [PLAN, DRIVER, Path(__file__).resolve(), PAIRED, NODE, *paths.values(), *extra,
             ROOT / "results/research/acg-audit/replay.json", *sorted((ROOT / "tools/polysim").glob("*.mjs"))]
    hashes = {str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p): digest(p) for p in files}
    PRIVATE.mkdir(parents=True, mode=0o700)
    PRIVATE.chmod(0o700)
    PUBLIC.parent.mkdir(parents=True, exist_ok=True)
    write(PRIVATE / "manifest.json", {"schedule": SCHEDULE, "stream": STREAM, "sha256": hashes}, True)
    jobs = [dict(h=h, receiver=r, mode=m, status="pending") for h, r, m in SCHEDULE]
    output = {"protocol": "adaptive-one-pair-recovery", "completed": False, "source_pairs_attempted": 2,
              "source_pairs_eligible": 1, "excluded_pair": {"track": "desert-3", "reason": "once_no_finish"},
              "manifest_sha256": digest(PRIVATE / "manifest.json"), "jobs": jobs}
    write(PUBLIC, output)
    payload_pair = dict(track=TRACK, seed=SEED, worker=WORKER, split=SPLIT)
    for arm, row in inputs.items():
        payload_pair[arm] = {k: row[k] for k in ("finish_ms", "input_sha256", "recording")}
    for task, job in zip(SCHEDULE, jobs, strict=True):
        for name, expected in hashes.items():
            p = Path(name)
            assert digest(p if p.is_absolute() else ROOT / p) == expected, name
        h, receiver, mode = task
        job["status"] = "running"
        write(PUBLIC, output)
        started = time.monotonic()
        try:
            payload = dict(pair=payload_pair, receiver=receiver, h=h, mode=mode, control=False)
            result = subprocess.run(["nice", "-n", "8", NODE, DRIVER], input=json.dumps(payload),
                                    capture_output=True, text=True, check=True, timeout=1800)
            raw = json.loads(result.stdout)
            validate(raw, task, pair, inputs)
            write(PRIVATE / f"{h}-{receiver}-{mode}.json", raw, True)
            strict = None
            if raw["finish_ms"] is not None:
                check = subprocess.run(["nice", "-n", "8", NODE, CHECK, TRACK], input=json.dumps(raw),
                                       capture_output=True, text=True, check=True, timeout=300)
                strict = json.loads(check.stdout)
                assert strict["fresh_process_verified"]
            reduced = {k: v for k, v in raw.items() if k != "recording"}
            job.update(reduced, status="completed", fresh_process_verified=bool(strict),
                       strict_checkpoint_audit=strict, total_wall_ms=round(1000*(time.monotonic()-started)))
            write(PUBLIC, output)
            print(h, receiver, mode, "completed", raw["terminal"], flush=True)
            if strict and strict["strict_violations"]:
                output["stopped_reason"] = "strict_checkpoint_violation"
                write(PUBLIC, output)
                print("Strict checkpoint violation; stopped dispatch", flush=True)
                return
        except Exception as exc:
            job.update(status="technical_error", error_type=type(exc).__name__)
            write(PUBLIC, output)
            write(PRIVATE / f"{h}-{receiver}-{mode}-error.json", {"error": repr(exc)}, True)
            print(h, receiver, mode, "technical error; stopped dispatch", file=sys.stderr)
            raise
    # All equal absolute decision times use the same stream and draw count.
    draws, locks = {}, {}
    for row in jobs:
        donor = row["receiver"] if row["mode"] == "own" else ({"standard":"once", "once":"standard"}[row["receiver"]])
        assert locks.setdefault((row["h"], donor), row["lock_sha256"]) == row["lock_sha256"]
        for tick, draw in [(row["b"] + row["h"], row["draws"]),
                           *((p["a"] + 1000, p["draws"]) for p in row["path"])]:
            assert draws.setdefault(tick, draw) == draw
    output["completed"] = True
    write(PUBLIC, output)


if __name__ == "__main__":
    main()
