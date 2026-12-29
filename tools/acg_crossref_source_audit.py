"""Post-acquisition audit of both fixed forced-prefix source attempts."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path

import acg_crossref_source as source

ROOT = source.ROOT
CHECK = ROOT / "tools/acg_crossref_source_check.mjs"
OUT = ROOT / "results/research/acg-followup/crossref/source-audit.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    os.chdir(ROOT)
    manifest = source.prepare()
    assert source.read(source.PRIVATE / "manifest.json") == manifest
    seal = source.digest(source.PRIVATE / "manifest.json")
    result = source.read(source.PUBLIC)
    assert result["completed"] and result["manifest_sha256"] == seal and len(result["jobs"]) == 2
    summaries = []
    extra = {
        "status",
        "total_wall_ms",
        "fresh_process_verified",
        "qualifying_distinct_prefix",
        "eligibility_reason",
        "fresh_check",
    }
    for task, public in zip(source.SCHEDULE, result["jobs"], strict=True):
        assert public["status"] == "completed" and (public["track"], public["stream"]) == task
        raw = source.read(source.PRIVATE / f"{task[0]}.json")
        source.validate(raw, task)
        assert {k: v for k, v in raw.items() if k != "recording"} == {k: v for k, v in public.items() if k not in extra}
        proc = subprocess.run(
            ["nice", "-n", "8", str(source.NODE), str(CHECK)],
            cwd=ROOT,
            input=json.dumps(raw),
            capture_output=True,
            text=True,
            check=True,
            timeout=300,
        )
        audit = json.loads(proc.stdout)
        assert audit["forced_prefix_reproduced"]
        if raw["finish_ms"] is not None:
            assert audit["fresh_process_verified"] and audit["forced_first_1000_verified"]
            assert audit["prefix_sha256"] == raw["prefix_sha256"]
            assert audit["equal_source_prefixes"] == raw["equal_source_prefixes"]
        else:
            assert not audit["fresh_process_verified"]
        eligible = raw["finish_ms"] is not None and not any(raw["equal_source_prefixes"])
        assert public["qualifying_distinct_prefix"] == eligible
        assert public["fresh_process_verified"] == (raw["finish_ms"] is not None)
        reason = (
            "distinct_from_imported_tas"
            if eligible
            else ("no_verified_finish" if raw["finish_ms"] is None else "matches_imported_tas")
        )
        assert public["eligibility_reason"] == reason
        summaries.append(
            dict(
                track=task[0],
                terminal=raw["terminal"],
                finish_ms=raw["finish_ms"],
                qualifying_distinct_prefix=eligible,
                independent_replay=audit,
            )
        )
    output = {
        "scope": "post-acquisition same-engine replay; no independent physics or failure replay",
        "jobs": summaries,
        "attempts": len(summaries),
        "qualifying_distinct_prefixes": sum(s["qualifying_distinct_prefix"] for s in summaries),
        "manifest_sha256": seal,
        "pilot_sha256": source.digest(source.PUBLIC),
        "audit_script_sha256": source.digest(Path(__file__)),
        "checker_sha256": source.digest(CHECK),
    }
    if args.write:
        source.write(OUT, output)
        print("Wrote", OUT.relative_to(ROOT))
    else:
        assert source.read(OUT) == output
        print("Reproduced forced-prefix inputs, successful replays and reduced summaries.")


if __name__ == "__main__":
    main()
