"""Post-acquisition audit of the fixed derived-source pair feasibility pilot."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path

import acg_crossref_pair as source

ROOT = source.ROOT
OUT = ROOT / "results/research/acg-followup/crossref/pairs-audit.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    os.chdir(ROOT)
    sources, manifest = source.prepare()
    manifest_path = source.PRIVATE / "manifest.json"
    assert source.read(manifest_path) == manifest
    seal = source.digest(manifest_path)
    output = source.read(source.PUBLIC)
    assert output["completed"] and output["manifest_sha256"] == seal
    assert len(output["jobs"]) == 4 and len(output["pairs"]) == 2
    summaries = []
    extra = {"status", "total_wall_ms", "fresh_process_verified", "strict_checkpoint_audit"}
    for task, public in zip(source.SCHEDULE, output["jobs"], strict=True):
        assert public["status"] == "completed" and [public[k] for k in ("track", "arm", "stream")] == list(task)
        raw = source.read(source.PRIVATE / f"{task[0]}-{task[1]}.json")
        source.validate(raw, task, sources)
        assert {k: v for k, v in raw.items() if k != "recording"} == {k: v for k, v in public.items() if k not in extra}
        for decision in raw["decisions"]:
            once_is_relaxed = task[1] == "once" and (raw["first_split"] is None or decision["s"] <= raw["first_split"])
            assert decision["selected"] == decision["winners"][1 if once_is_relaxed else 0]
        strict = None
        if raw["finish_ms"] is not None:
            check = subprocess.run(
                ["nice", "-n", "8", str(source.NODE), str(source.CHECK), "verify", task[0]],
                cwd=ROOT,
                input=json.dumps(raw),
                capture_output=True,
                text=True,
                check=True,
                timeout=300,
            )
            strict = json.loads(check.stdout)
            assert strict["fresh_process_verified"] and not strict["strict_violations"]
        assert public["fresh_process_verified"] == bool(strict)
        assert public["strict_checkpoint_audit"] == strict
        summaries.append(
            {
                k: public[k]
                for k in ("track", "arm", "stream", "terminal", "finish_ms", "ticks", "first_split", "input_sha256")
            }
        )
    assessed = []
    for track, expected in zip(("desert-3", "winter-1"), output["pairs"], strict=True):
        rows = [source.read(source.PRIVATE / f"{track}-{arm}.json") for arm in ("standard", "once")]
        proc = subprocess.run(
            ["nice", "-n", "8", str(source.NODE), str(source.CHECK), "assess", track],
            cwd=ROOT,
            input=json.dumps(rows),
            capture_output=True,
            text=True,
            check=True,
            timeout=300,
        )
        actual = json.loads(proc.stdout)
        assert actual == expected and actual["track"] == track
        assessed.append(actual)
    audit = {
        "scope": "post-acquisition same-engine replay and assessment; not independent physics",
        "source_count": 2,
        "arm_count": len(summaries),
        "fresh_verified_finishes": sum(x["finish_ms"] is not None for x in summaries),
        "eligible_pairs": sum(x["eligible"] for x in assessed),
        "jobs": summaries,
        "pairs": assessed,
        "manifest_sha256": seal,
        "pilot_sha256": source.digest(source.PUBLIC),
        "audit_script_sha256": source.digest(Path(__file__)),
    }
    if args.write:
        source.write(OUT, audit)
        print("Wrote", OUT.relative_to(ROOT))
    else:
        assert source.read(OUT) == audit
        print("Reproduced all four arms' validation and both pair assessments.")


if __name__ == "__main__":
    main()
