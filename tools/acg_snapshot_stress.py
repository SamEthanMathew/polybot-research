"""Run a sealed 15-case, two-process offline snapshot diagnostic."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NODE = Path.home() / ".local/node/bin/node"
PLAN = ROOT / "docs/research/acg-followup/snapshot/PROTOCOL.md"
SCRIPT = ROOT / "tools/acg_snapshot_stress.mjs"
META = ROOT / "results/research/acg-audit/replay.json"
PRIVATE = ROOT / "runs/research/acg-followup/snapshot"
OUTPUT = ROOT / "results/research/acg-followup/snapshot/results.json"
TRACKS = ("desert-1", "summer-5", "summer-7", "winter-3", "winter-5")
CUTS = (1000, 5000, 10000)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inputs():
    meta = json.loads(META.read_text())
    cache = ROOT / ".cache/polytrack" / meta["game"]
    paths = [PLAN, SCRIPT, Path(__file__).resolve(), META, NODE]
    paths += sorted((ROOT / "tools/polysim").glob("*.mjs"))
    paths += sorted(path for path in cache.iterdir() if path.is_file())
    paths += [cache / "tracks" / f"{track}.json" for track in TRACKS]
    paths += [ROOT / "runs/tas" / f"{track}.json" for track in TRACKS]
    return {
        "study": "fixed multi-track offline snapshot/restore check",
        "schedule": [[track, cut] for track in TRACKS for cut in CUTS],
        "node": subprocess.check_output([str(NODE), "--version"], text=True).strip(),
        "python": sys.version.split()[0],
        "git_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "files": {str(path): digest(path) for path in paths},
    }


def write_json(path, data, private=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".part")
    temp.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n")
    if private:
        temp.chmod(0o600)
    os.replace(temp, path)


def run():
    if OUTPUT.exists() or PRIVATE.exists():
        raise ValueError("existing snapshot attempt requires inspection; do not overwrite")
    manifest = inputs()
    if manifest["node"] != "v24.11.1":
        raise ValueError("unexpected Node version")
    PRIVATE.mkdir(parents=True, mode=0o700)
    PRIVATE.chmod(0o700)
    manifest_path = PRIVATE / "manifest.json"
    write_json(manifest_path, manifest, private=True)
    seal = digest(manifest_path)
    out = {"completed": False, "manifest_sha256": seal, "schedule": manifest["schedule"], "cases": []}
    write_json(OUTPUT, out)
    for track in TRACKS:
        try:
            if inputs() != manifest or digest(manifest_path) != seal:
                raise ValueError("inputs changed after sealing")
            results = []
            for _ in range(2):
                proc = subprocess.run(
                    ["nice", "-n", "8", str(NODE), str(SCRIPT), track],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    check=True,
                    timeout=600,
                )
                results.append(json.loads(proc.stdout))
            if results[0] != results[1] or results[0]["track"] != track:
                raise ValueError("fresh processes disagree")
            rows = results[0]["cases"]
            if [r["cut_ms"] for r in rows] != list(CUTS) or not all(r["matched"] for r in rows):
                raise ValueError("incomplete or failed track schedule")
            out["cases"].extend(rows)
            write_json(OUTPUT, out)
            print(track, "passed all three cuts in both fresh processes", flush=True)
        except Exception as exc:
            out["technical_failure"] = {"track": track, "error_type": type(exc).__name__}
            write_json(OUTPUT, out)
            raise
    if inputs() != manifest or digest(manifest_path) != seal:
        out["technical_failure"] = {"track": None, "error_type": "post_run_seal_mismatch"}
        write_json(OUTPUT, out)
        raise ValueError("sealed input changed during the run")
    if len(out["cases"]) != len(TRACKS) * len(CUTS):
        raise ValueError("incomplete fixed schedule")
    out["completed"] = True
    write_json(OUTPUT, out)
    print("Completed all 15 cases; no private recordings or state bytes published.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    if not args.run:
        out = json.loads(OUTPUT.read_text())
        manifest_path = PRIVATE / "manifest.json"
        if not out["completed"] or digest(manifest_path) != out["manifest_sha256"]:
            raise ValueError("incomplete run or changed manifest")
        if json.loads(manifest_path.read_text()) != inputs():
            raise ValueError("sealed input changed after the run")
        if len(out["cases"]) != 15:
            raise ValueError("wrong output case count")
        print("Verified the complete 15-case snapshot diagnostic and input seal.")
        return
    run()


if __name__ == "__main__":
    main()
