"""Replay existing same-donor handoffs to characterize physical state differences."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import statistics
import subprocess
import sys
from collections import Counter
from pathlib import Path

if __package__:
    from . import acg_release_runs as release
else:
    import acg_release_runs as release

s = release.study
ROOT = s.ROOT
DOC = ROOT / "docs/research/acg-followup/state/PROTOCOL.md"
SCRIPT = ROOT / "tools/acg_handoff_state.mjs"
DATA = ROOT / "results/research/acg-exchange"
OUT = ROOT / "results/research/acg-followup/state"
PRIVATE = ROOT / "runs/research/acg-followup/state"
NODE = Path.home() / ".local/node/bin/node"
TRACKS = tuple(s.DEV)
KEY = ("track", "seed", "worker", "donor")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def csv_key(row):
    return row["track"], int(row["seed"]), int(row["worker"]), row["donor"]


def unique(rows, key):
    result = {}
    for row in rows:
        k = key(row)
        if k in result:
            raise ValueError(f"duplicate key {k}")
        result[k] = row
    return result


def prepare():
    pairs, arms = release.source()
    separation = unique([r for r in read_csv(DATA / "paired_separation.csv") if r["seconds"] == "3"], csv_key)
    outcomes = unique([r for r in read_csv(DATA / "donor_pairs.csv") if r["seconds"] == "3"], csv_key)
    expected = {(t, seed, worker, arm) for t, seed, worker in pairs for arm in release.RECEIVERS}
    if set(separation) != set(outcomes) or set(outcomes) != expected or len(expected) != 244:
        raise ValueError("three-second measurement, outcome and eligible-pair schedules differ")
    sources = [
        DOC,
        SCRIPT,
        Path(__file__).resolve(),
        Path(release.__file__).resolve(),
        Path(s.__file__).resolve(),
        release.PLAN,
        release.DEV,
        s.AUDIT / "replay.json",
        DATA / "paired_separation.csv",
        DATA / "donor_pairs.csv",
        NODE,
        *sorted(s.JS.parent.glob("*.mjs")),
        *(ROOT / f"runs/tas/{track}.json" for track in TRACKS),
        *(s.path_for("dev", *key) for key in sorted(pairs)),
        *sorted(release.HISTORY.glob("swap-*.json")),
    ]
    manifest = {
        "study": "exploratory three-second same-donor state reconstruction",
        "schedule": [list(k) for k in sorted(pairs)],
        "node": subprocess.check_output([str(NODE), "--version"], text=True).strip(),
        "python": sys.version.split()[0],
        "git_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "inputs": {str(p): digest(p) for p in sources},
    }
    if manifest["node"] != "v24.11.1":
        raise ValueError("unexpected Node version")
    return pairs, arms, separation, outcomes, manifest


def ensure_manifest(manifest, collect):
    path = PRIVATE / "manifest.json"
    PRIVATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    PRIVATE.chmod(0o700)
    if path.exists():
        if json.loads(path.read_text()) != manifest:
            raise ValueError("source, schedule or tool changed after manifest creation")
    elif collect:
        s.write(path, manifest)
    else:
        raise ValueError("missing sealed reconstruction manifest")
    return digest(path)


def reconstruct(track, pairs, arms, separation, seal):
    path = PRIVATE / f"{track}.json"
    if path.exists():
        saved = json.loads(path.read_text())
        if saved["manifest_sha256"] != seal:
            raise ValueError("track batch has a different manifest")
        return saved
    items = []
    for k in sorted(k for k in pairs if k[0] == track):
        pair = release.payload((*k, "standard", 0, "immediate"), arms)["pair"]
        expected = {
            arm: {
                "separation_m": float(separation[*k, arm]["separation_m"]),
                "heading_deg": float(separation[*k, arm]["heading_deg"]),
            }
            for arm in release.RECEIVERS
        }
        items.append(dict(pair=pair, expected=expected))
    if not items:
        raise ValueError("track schedule is empty")
    proc = subprocess.run(
        ["nice", "-n", "8", str(NODE), str(SCRIPT)],
        input=json.dumps(dict(name=track, pairs=items)),
        text=True,
        cwd=ROOT,
        capture_output=True,
        check=True,
    )
    raw = json.loads(proc.stdout)
    if raw["track"] != track or len(raw["rows"]) != 2 * len(items):
        raise ValueError("wrong reconstructed track batch")
    saved = dict(manifest_sha256=seal, **raw)
    s.write(path, saved)
    print("Reconstructed", track, len(raw["rows"]), "handoffs;", raw["ticks"], "simulation steps", flush=True)
    return saved


def group(rows):
    def measure(key):
        values = [r[key] for r in rows]
        return {"median": statistics.median(values), "min": min(values), "max": max(values)} if values else None

    result = {
        "cases": len(rows),
        "pairs": len({(r["track"], r["seed"], r["worker"]) for r in rows}),
        "same_contacts": sum(r["same_contacts"] for r in rows),
        "same_checkpoint": sum(r["same_checkpoint"] for r in rows),
        "speed_gap_mps": measure("speed_gap_mps"),
        "velocity_gap_10ms_mps": measure("velocity_gap_10ms_mps"),
    }
    return result


def combine(batches, separation, outcomes, seal, manifest):
    rows = []
    for batch in batches:
        rows.extend(batch["rows"])
    index = unique(rows, lambda r: tuple(r[k] for k in KEY))
    if set(index) != set(separation) or set(index) != set(outcomes) or len(index) != 244:
        raise ValueError("reconstructed rows do not match the original 244 cases")
    for k, row in index.items():
        expected = separation[k]
        outcome = outcomes[k]
        for field in ("separation_m", "heading_deg"):
            if not math.isclose(row[field], float(expected[field]), rel_tol=1e-12, abs_tol=1e-9):
                raise ValueError(f"{field} mismatch for {k}")
        if int(expected["b"]) != row["b"] or row["seconds"] != 3:
            raise ValueError(f"handoff mismatch for {k}")
        row["donor_finish"] = int(outcome["donor_finish"])
        row["other_finish"] = int(outcome["other_finish"])
    rows.sort(key=lambda r: tuple(r[k] for k in KEY))
    selected = [r for r in rows if r["separation_m"] <= 0.25 and r["heading_deg"] <= 5]
    categories = {(1, 1): "both", (1, 0): "donor_only", (0, 1): "other_only", (0, 0): "neither"}
    n = Counter((r["donor_finish"], r["other_finish"]) for r in selected)
    if tuple(n[v] for v in categories) != (90, 35, 2, 2):
        raise ValueError("previously audited 25 cm outcome table does not reproduce")
    summary = {
        "status": "post-hoc exploratory; no new recovery outcomes or independent samples",
        "selection": "same donor playback for 3 seconds, position ≤0.25 m, heading ≤5 degrees",
        "manifest_sha256": seal,
        "node": manifest["node"],
        "all_244": group(rows),
        "selected_129": group(selected),
        "outcomes": {
            name: group([r for r in selected if (r["donor_finish"], r["other_finish"]) == k])
            for k, name in categories.items()
        },
        "by_track": {track: group([r for r in selected if r["track"] == track]) for track in TRACKS},
        "total_replay_ticks": sum(b["ticks"] for b in batches),
    }
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode(), (json.dumps(summary, indent=2, sort_keys=True) + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", action="store_true", help="Replay the full fixed schedule offline and write data")
    args = parser.parse_args()
    pairs, arms, separation, outcomes, manifest = prepare()
    seal = ensure_manifest(manifest, args.collect)
    batches = []
    for track in TRACKS:
        if not args.collect and not (PRIVATE / f"{track}.json").exists():
            raise ValueError("missing track batch; run --collect with the private inputs")
        batches.append(reconstruct(track, pairs, arms, separation, seal))
    _, _, _, _, after = prepare()
    if after != manifest or digest(PRIVATE / "manifest.json") != seal:
        raise ValueError("sealed inputs changed during reconstruction")
    data, summary = combine(batches, separation, outcomes, seal, manifest)
    outputs = {"handoff_states.csv": data, "summary.json": summary}
    if args.collect:
        OUT.mkdir(parents=True, exist_ok=True)
        for name, content in outputs.items():
            (OUT / name).write_bytes(content)
            print("Wrote", (OUT / name).relative_to(ROOT))
    else:
        for name, content in outputs.items():
            if (OUT / name).read_bytes() != content:
                raise ValueError(f"stale output {name}")
        print("Reproduced all handoff-state summaries from sealed track batches.")


if __name__ == "__main__":
    main()
