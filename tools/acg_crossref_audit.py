"""Post-acquisition audit of the fixed crossed-reference pilot and handoffs."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path

import acg_crossref_run as source

ROOT = source.ROOT
HANDOFF = ROOT / "tools/acg_crossref_handoff_check.mjs"
OUT = ROOT / "results/research/acg-followup/crossref/audit.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    os.chdir(ROOT)
    pair, inputs, previous, manifest = source.prepare()
    saved_manifest = source.read(source.PRIVATE / "manifest.json")
    assert saved_manifest == manifest
    seal = source.digest(source.PRIVATE / "manifest.json")
    result = source.read(source.PUBLIC)
    assert result["completed"] and result["manifest_sha256"] == seal and len(result["cases"]) == 4
    payload_pair = dict(track="winter-1", seed=510001, worker=0, split=1000)
    for arm, row in inputs.items():
        payload_pair[arm] = {k: row[k] for k in ("finish_ms", "input_sha256", "recording")}
    summaries = []
    for task, public in zip(source.SCHEDULE, result["cases"], strict=True):
        assert public["status"] == "completed" and [public[k] for k in ("receiver", "mode")] == list(task)
        raw = source.read(source.PRIVATE / f"{task[0]}-{task[1]}.json")
        source.validate(raw, task, pair)
        for key, value in raw.items():
            if key != "arms":
                assert public[key] == value, key
        replay = subprocess.run(
            ["nice", "-n", "8", str(source.NODE), str(HANDOFF)],
            cwd=ROOT,
            input=json.dumps(dict(pair=payload_pair, receiver=task[0], mode=task[1])),
            capture_output=True,
            text=True,
            check=True,
            timeout=300,
        )
        handoff = json.loads(replay.stdout)
        stable_fields = tuple(k for k in handoff if k != "memory_sha256")
        assert all(handoff[k] == raw["handoff"][k] for k in stable_fields), f"visible handoff mismatch for {task}"
        # The observed whole-memory difference has not been localized; identical
        # public car-state bytes do not prove hidden physical-state equivalence.
        # The acquisition checks restored in-process WASM heap bytes and car
        # fields, not every JavaScript global, closure or module variable.
        full_memory_match = handoff["memory_sha256"] == raw["handoff"]["memory_sha256"]
        baseline = source.compare_baseline(raw, previous)
        assert baseline == public["prior_original_reference_comparison"]
        arms = []
        for original, reduced in zip(raw["arms"], public["arms"], strict=True):
            assert {k: v for k, v in original.items() if k != "recording"} == {
                k: v for k, v in reduced.items() if k not in ("fresh_process_verified", "strict_checkpoint_audit")
            }
            strict = None
            if original["finish_ms"] is not None:
                chk = subprocess.run(
                    ["nice", "-n", "8", str(source.NODE), str(source.CHECK), "winter-1"],
                    cwd=ROOT,
                    input=json.dumps(dict(track="winter-1", **original)),
                    capture_output=True,
                    text=True,
                    check=True,
                    timeout=300,
                )
                strict = json.loads(chk.stdout)
                assert strict["fresh_process_verified"] and not strict["strict_violations"]
            assert reduced["fresh_process_verified"] == bool(strict)
            assert reduced["strict_checkpoint_audit"] == strict
            arms.append({k: reduced[k] for k in ("reference", "terminal", "finish_ms", "ticks", "input_sha256")})
        summaries.append(
            dict(
                receiver=task[0],
                mode=task[1],
                handoff_visible_state_and_input_match=True,
                full_memory_sha256_match=full_memory_match,
                prior_output_digest_comparable=raw["arms"][0]["finish_ms"] is not None,
                prior_original_reference_comparison=baseline,
                arms=arms,
            )
        )
    output = {
        "scope": "same-engine fresh replay; in-process snapshot covers WASM heap and shallow car, not all JS state",
        "case_count": len(summaries),
        "arm_count": sum(len(c["arms"]) for c in summaries),
        "successful_fresh_replays": sum(a["finish_ms"] is not None for c in summaries for a in c["arms"]),
        "prior_successful_output_digest_matches": sum(
            c["prior_output_digest_comparable"] and c["prior_original_reference_comparison"]["input_sha256"]
            for c in summaries
        ),
        "prior_failed_outputs_without_comparable_digest": sum(
            not c["prior_output_digest_comparable"] for c in summaries
        ),
        "manifest_sha256": seal,
        "pilot_sha256": source.digest(source.PUBLIC),
        "audit_script_sha256": source.digest(Path(__file__)),
        "handoff_script_sha256": source.digest(HANDOFF),
        "cases": summaries,
    }
    if args.write:
        source.write(OUT, output)
        print("Wrote", OUT.relative_to(ROOT))
    else:
        assert source.read(OUT) == output
        print("Reproduced all crossed-reference handoffs, successful replays and reduced summaries.")


if __name__ == "__main__":
    main()
