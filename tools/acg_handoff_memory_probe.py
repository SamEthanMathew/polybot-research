"""Compare fresh-process handoff heaps privately and publish only aggregate differences."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import acg_crossref_run as source

ROOT = source.ROOT
PLAN = ROOT / "docs/research/acg-followup/memory-probe/PROTOCOL.md"
SCRIPT = ROOT / "tools/acg_handoff_memory_probe.mjs"
PRIVATE = ROOT / "runs/research/acg-followup/memory-probe"
OUT = ROOT / "results/research/acg-followup/memory-probe/results.json"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fingerprint():
    pair, inputs, previous, manifest = source.prepare()
    if source.read(source.PRIVATE / "manifest.json") != manifest:
        raise ValueError("crossed-reference source manifest differs")
    pilot = source.read(source.PUBLIC)
    if not pilot["completed"] or len(pilot["cases"]) != 4:
        raise ValueError("crossed-reference schedule incomplete")
    files = [PLAN, SCRIPT, Path(__file__).resolve(), source.PUBLIC, source.PRIVATE / "manifest.json"]
    meta = {
        "study": "post-hoc fresh-process memory/state probe",
        "schedule": [list(x) for x in source.SCHEDULE],
        "previous_manifest_sha256": digest(source.PRIVATE / "manifest.json"),
        "source_files": {str(p): digest(p) for p in files},
        "python": sys.version.split()[0],
    }
    return pair, inputs, pilot, manifest, meta


def diff_bytes(a, b):
    page = 65536
    counts = []
    for start in range(0, max(len(a), len(b)), page):
        left, right = a[start : start + page], b[start : start + page]
        count = sum(x != y for x, y in zip(left, right, strict=False)) + abs(len(left) - len(right))
        if count:
            counts.append({"page": start // page, "differing_bytes": count})
    return counts


def main():
    os.chdir(ROOT)
    if PRIVATE.exists() or OUT.exists():
        raise ValueError("existing memory-probe attempt requires inspection")
    _, inputs, pilot, original, manifest = fingerprint()
    PRIVATE.mkdir(parents=True, mode=0o700)
    PRIVATE.chmod(0o700)
    source.write(PRIVATE / "manifest.json", manifest, True)
    seal = digest(PRIVATE / "manifest.json")
    output = {"completed": False, "manifest_sha256": seal, "schedule": manifest["schedule"], "cases": []}
    source.write(OUT, output)
    payload_pair = dict(track="winter-1", seed=510001, worker=0, split=1000)
    for arm, row in inputs.items():
        payload_pair[arm] = {k: row[k] for k in ("finish_ms", "input_sha256", "recording")}
    for task, prior in zip(source.SCHEDULE, pilot["cases"], strict=True):
        try:
            _, _, _, current_original, current = fingerprint()
            if current != manifest or current_original != original or digest(PRIVATE / "manifest.json") != seal:
                raise ValueError("sealed inputs changed")
            results = []
            for _ in range(2):
                proc = subprocess.run(
                    ["nice", "-n", "8", str(source.NODE), str(SCRIPT)],
                    cwd=ROOT,
                    input=json.dumps(dict(pair=payload_pair, receiver=task[0], mode=task[1])),
                    text=True,
                    capture_output=True,
                    timeout=600,
                )
                if proc.returncode:
                    raise ValueError("private handoff probe subprocess failed")
                result = json.loads(proc.stdout)
                heap = base64.b64decode(result.pop("memory_base64"), validate=True)
                if hashlib.sha256(heap).hexdigest() != result["memory_sha256"]:
                    raise ValueError("private heap digest mismatch")
                results.append((result, heap))
            left, right = results
            stable = ("frame", "checkpoint", "state_sha256", "prefix_sha256", "lock_sha256")
            if any(left[0][key] != prior["handoff"][key] or right[0][key] != prior["handoff"][key] for key in stable):
                raise ValueError("exposed handoff does not match prior case")
            if len(left[0]["states"]) != 1000 or len(right[0]["states"]) != 1000:
                raise ValueError("follow-on state sequence incomplete")
            differences = [
                i + 1 for i, (a, b) in enumerate(zip(left[0]["states"], right[0]["states"], strict=True)) if a != b
            ]
            pages = diff_bytes(left[1], right[1])
            output["cases"].append(
                {
                    "receiver": task[0],
                    "mode": task[1],
                    "handoff_visible_state_and_input_match": True,
                    "heap_hashes": [left[0]["memory_sha256"], right[0]["memory_sha256"]],
                    "heap_bytes": [len(left[1]), len(right[1])],
                    "heap_differing_bytes": sum(x["differing_bytes"] for x in pages),
                    "heap_differing_pages": len(pages),
                    "heap_page_differences": pages,
                    "follow_on_ticks": 1000,
                    "follow_on_differing_state_records": len(differences),
                    "first_differing_state_offset": differences[0] if differences else None,
                }
            )
            source.write(OUT, output)
            print(task[0], task[1], "completed two-process comparison", flush=True)
        except Exception as exc:
            output["technical_failure"] = {"receiver": task[0], "mode": task[1], "error_type": type(exc).__name__}
            source.write(OUT, output)
            raise
    _, _, _, current_original, current = fingerprint()
    if current != manifest or current_original != original or digest(PRIVATE / "manifest.json") != seal:
        raise ValueError("sealed inputs changed after collection")
    output["completed"] = True
    source.write(OUT, output)
    print("Completed the fixed four-case memory/state diagnostic without writing raw heap data.")


if __name__ == "__main__":
    main()
