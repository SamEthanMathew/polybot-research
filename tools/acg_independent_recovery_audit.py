"""Read-only integrity and fresh-process replay audit for the one-pair pilot."""
import json
from pathlib import Path
import subprocess

import acg_independent_recovery as r


def main():
    manifest_path = r.PRIVATE / "manifest.json"
    report = r.read(r.PUBLIC)
    manifest = r.read(manifest_path)
    assert report["manifest_sha256"] == r.digest(manifest_path)
    assert report["completed"] and manifest["schedule"] == [list(x) for x in r.SCHEDULE]
    assert manifest["stream"] == r.STREAM and len(report["jobs"]) == 8
    assert (report["source_pairs_attempted"], report["source_pairs_eligible"]) == (2, 1)
    for name, expected in manifest["sha256"].items():
        p = Path(name)
        assert r.digest(p if p.is_absolute() else r.ROOT / p) == expected, name
    previous = r.read(r.PAIRED)
    pair = next(x for x in previous["pairs"] if x["track"] == r.TRACK)
    assert pair["eligible"]
    excluded = next(x for x in previous["pairs"] if x["track"] == "desert-3")
    assert excluded["exclusion_reasons"] == ["once_no_finish"]
    inputs = {a: r.read(r.ROOT / f"runs/research/acg-followup/independent/paired-feasibility/{r.TRACK}-{a}.json")
              for a in ("standard", "once")}
    draws, locks, finishes = {}, {}, 0
    result = {}
    for task, published in zip(r.SCHEDULE, report["jobs"], strict=True):
        h, receiver, mode = task
        raw = r.read(r.PRIVATE / f"{h}-{receiver}-{mode}.json")
        r.validate(raw, task, pair, inputs)
        assert published["status"] == "completed" and "recording" not in published
        assert all(published[k] == v for k, v in raw.items() if k != "recording")
        donor = receiver if mode == "own" else {"standard":"once", "once":"standard"}[receiver]
        assert locks.setdefault((h, donor), raw["lock_sha256"]) == raw["lock_sha256"]
        for tick, draw in [(raw["b"] + h, raw["draws"]),
                           *((q["a"] + 1000, q["draws"]) for q in raw["path"])]:
            assert draws.setdefault(tick, draw) == draw
        if raw["finish_ms"] is not None:
            verified = subprocess.run([r.NODE, r.CHECK, r.TRACK], input=json.dumps(raw),
                                      capture_output=True, text=True, check=True, timeout=300, cwd=r.ROOT)
            assert json.loads(verified.stdout) == published["strict_checkpoint_audit"]
            assert not published["strict_checkpoint_audit"]["strict_violations"]
            finishes += 1
        else:
            assert not published["fresh_process_verified"] and published["strict_checkpoint_audit"] is None
        result[task] = raw["finish_ms"] is not None
    counts = {}
    for h in (3000, 8000):
        cells = {"both": 0, "own_only": 0, "exchange_only": 0, "neither": 0}
        for receiver in ("standard", "once"):
            own, exchanged = (result[h, receiver, mode] for mode in ("own", "exchange"))
            cells["both" if own and exchanged else "own_only" if own else "exchange_only" if exchanged else "neither"] += 1
        counts[str(h)] = cells
    print(json.dumps({"jobs": len(report["jobs"]), "verified_finishes": finishes,
                      "sealed_inputs": len(manifest["sha256"]), "paired_cells": counts,
                      "ticks": sum(j["ticks"] for j in report["jobs"])}))


if __name__ == "__main__":
    main()
