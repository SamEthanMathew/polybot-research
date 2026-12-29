"""Reclassify each fixed long-cap pilot trajectory against both finish thresholds."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "results/research/acg-followup/slack/pilot.json"
AUDIT = ROOT / "results/research/acg-followup/slack/independent-audit.json"
PLAN = ROOT / "docs/research/acg-followup/slack/same-trajectory-plan.md"
OUT = ROOT / "results/research/acg-followup/slack/same-trajectory.json"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def calculate():
    pilot = json.loads(PILOT.read_text())
    audit = json.loads(AUDIT.read_text())
    if len(pilot["rows"]) != 16 or audit["rows"] != pilot["rows"] or audit["pilot_json_sha256"] != sha(PILOT):
        raise ValueError("pilot and independently audited source differ")
    selected = [r for r in pilot["rows"] if r["allowance"] == 2000]
    expected = {
        (track, mode, width) for track in ("desert-1", "winter-5") for mode in ("own", "exchange") for width in (1, 4)
    }
    keys = {(r["track"], r["mode"], r["width"]) for r in selected}
    if len(selected) != 8 or keys != expected:
        raise ValueError("long-cap schedule is incomplete or duplicated")
    rows = []
    for r in selected:
        if r["h"] != 8000 or r["receiver"] != "standard":
            raise ValueError("unexpected handoff")
        finish = r["finish_ms"]
        if (finish is not None) != (r["terminal"] == "finish") or (finish is not None and r["verified"] is not True):
            raise ValueError("finish and verification disagree")
        if finish is not None and finish > r["base_ms"] + 2000:
            raise ValueError("finish exceeds the long threshold")
        rows.append(
            {
                "track": r["track"],
                "mode": r["mode"],
                "width": r["width"],
                "terminal": r["terminal"],
                "finish_offset_ms": None if finish is None else finish - r["base_ms"],
                "finish_by_300_ms": finish is not None and finish <= r["base_ms"] + 300,
                "finish_by_2000_ms": finish is not None and finish <= r["base_ms"] + 2000,
            }
        )
    rows.sort(key=lambda r: (r["track"], r["mode"], r["width"]))
    counts = Counter((r["finish_by_300_ms"], r["finish_by_2000_ms"]) for r in rows)
    return {
        "status": "post-hoc threshold reclassification; no new trajectories",
        "pilot_sha256": sha(PILOT),
        "audit_sha256": sha(AUDIT),
        "plan_sha256": sha(PLAN),
        "script_sha256": sha(Path(__file__)),
        "cases": len(rows),
        "both_thresholds": counts[True, True],
        "long_only": counts[False, True],
        "neither_observed": counts[False, False],
        "rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    output = (json.dumps(calculate(), indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    if args.write:
        OUT.write_bytes(output)
        print("Wrote", OUT.relative_to(ROOT))
    elif OUT.read_bytes() == output:
        print("Reproduced all eight same-trajectory threshold labels.")
    else:
        raise ValueError("stale same-trajectory output")


if __name__ == "__main__":
    main()
