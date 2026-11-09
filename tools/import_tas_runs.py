"""Convert polytrack-tas run files into leaderboard-export-format JSONs that the search tools accept with --export.

Source: github.com/nickita-khylkouski/polytrack-tas (MIT licence, credit in docs/paper/references.md as PolyTAS), cloned
into the gitignored cache. Reads only its `runs/<track>/*.json` files (recording strings and claimed finish frames); its
tools, track data and game copies are not used. Output goes to gitignored `runs/tas/<track>.json`, entries sorted by
time, position 1 = fastest. Recordings are not verified here: run tools/polysim/tas_fidelity.mjs before any use.

Usage: .venv/bin/python tools/import_tas_runs.py [--repo .cache/polytrack-tas] [--out runs/tas]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

SOURCE = "github.com/nickita-khylkouski/polytrack-tas"


def track_name(tas_name: str) -> str:
    """polytrack-tas names (summer5) to ours (summer-5)."""
    m = re.fullmatch(r"(summer|winter|desert)(\d+)", tas_name)
    if not m:
        raise ValueError(f"unknown track name {tas_name!r}")
    return f"{m[1]}-{m[2]}"


def convert(track_dir: Path, commit: str | None) -> dict:
    runs = [json.loads(p.read_text()) for p in sorted(track_dir.glob("*.json"))]
    for run in runs:
        if not str(run.get("recording", "")).startswith("eN") or int(run["frames"]) <= 0:
            raise ValueError(f"{track_dir}: malformed run {run.get('frames')}")
        if run["track"] != track_dir.name:
            raise ValueError(f"{track_dir}: run is for {run['track']}")
    runs.sort(key=lambda r: (int(r["frames"]), r.get("date", "")))
    entries = [{"position": i + 1, "frames": int(r["frames"]), "recording": r["recording"], "author": r.get("author"),
                "date": r.get("date"), "tool": r.get("tool")} for i, r in enumerate(runs)]
    return {"schema": "polybot.tas-import.v1", "source": SOURCE, "source_commit": commit, "licence": "MIT",
            "track_name": track_name(track_dir.name), "tas_track": track_dir.name, "entries": entries}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--repo", type=Path, default=Path(".cache/polytrack-tas"))
    parser.add_argument("--out", type=Path, default=Path("runs/tas"))
    args = parser.parse_args()
    try:
        commit = subprocess.run(["git", "-C", str(args.repo), "rev-parse", "HEAD"], capture_output=True, text=True,
                                check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    args.out.mkdir(parents=True, exist_ok=True)
    for track_dir in sorted(p for p in (args.repo / "runs").iterdir() if p.is_dir()):
        doc = convert(track_dir, commit)
        (args.out / f"{doc['track_name']}.json").write_text(json.dumps(doc, indent=1))
        print(doc["track_name"], [e["frames"] for e in doc["entries"]])


if __name__ == "__main__":
    main()
