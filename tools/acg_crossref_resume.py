"""Document one interrupted case, then resume the original sealed acquisition."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import acg_crossref_run as source


def main():
    pair, _, _, manifest = source.prepare()
    manifest_path = source.PRIVATE / "manifest.json"
    assert source.read(manifest_path) == manifest
    seal = source.digest(manifest_path)
    output = source.read(source.PUBLIC)
    assert output["manifest_sha256"] == seal and not output["completed"]
    assert [(r["receiver"], r["mode"], r["status"]) for r in output["cases"]] == [
        ("standard", "own", "completed"),
        ("standard", "exchange", "completed"),
        ("once", "own", "running"),
        ("once", "exchange", "pending"),
    ]
    assert not (source.PRIVATE / "once-own.json").exists(), "partial raw case requires manual inspection"
    for task, public in zip(source.SCHEDULE[:2], output["cases"][:2], strict=True):
        raw = source.read(source.PRIVATE / f"{task[0]}-{task[1]}.json")
        source.validate(raw, task, pair)
        for key, value in raw.items():
            if key != "arms":
                assert public[key] == value
        for original, reduced in zip(raw["arms"], public["arms"], strict=True):
            assert {k: v for k, v in original.items() if k != "recording"} == {
                k: v for k, v in reduced.items() if k not in ("fresh_process_verified", "strict_checkpoint_audit")
            }
            assert reduced["fresh_process_verified"] == (original["finish_ms"] is not None)
            if original["finish_ms"] is not None:
                assert reduced["strict_checkpoint_audit"]["strict_violations"] == []
    event = {
        "observed_at_utc": datetime.now(UTC).isoformat(),
        "observed_process_exit_code": 143,
        "case": ["once", "own"],
        "partial_case_file_present": False,
        "interpretation": "coordinator was interrupted; cause is unknown; no outcome was recorded",
        "action": "rerun same scheduled case using unchanged sealed acquisition driver",
        "resume_script_sha256": source.digest(Path(__file__).resolve()),
        "original_manifest_sha256": seal,
    }
    audit_path = source.PRIVATE / "interruption-001.json"
    assert not audit_path.exists() and "interruptions" not in output
    source.write(audit_path, {"event": event, "prior_public_state": output}, True)
    output["interruptions"] = [event]
    output["cases"][2]["status"] = "pending"
    source.write(source.PUBLIC, output)
    print("Recorded interrupted fixed case; resuming unchanged sealed schedule.", flush=True)
    source.main()


if __name__ == "__main__":
    main()
